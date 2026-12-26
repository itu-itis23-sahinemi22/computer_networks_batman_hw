#include "Batman.h"

#include <algorithm>
#include <sstream>

#include "inet/common/ModuleAccess.h"
#include "inet/common/packet/Packet.h"
#include "inet/linklayer/common/InterfaceTag_m.h"
#include "inet/networklayer/common/HopLimitTag_m.h"
#include "inet/networklayer/common/L3AddressTag_m.h"
#include "inet/networklayer/ipv4/Ipv4InterfaceData.h"
#include "inet/transportlayer/common/L4PortTag_m.h"

namespace inet {

Define_Module(Batman);

static const int TQ_MAX = 255;
enum { KIND_OGM_TIMER = 1, KIND_PURGE_TIMER, KIND_DELAYED_SEND };

simsignal_t Batman::ogmSentSignal = registerSignal("ogmSent");
simsignal_t Batman::ogmForwardedSignal = registerSignal("ogmForwarded");
simsignal_t Batman::ogmReceivedSignal = registerSignal("ogmReceived");
simsignal_t Batman::ogmDroppedSignal = registerSignal("ogmDropped");
simsignal_t Batman::controlBytesSentSignal = registerSignal("controlBytesSent");
simsignal_t Batman::routeChangedSignal = registerSignal("routeChanged");
simsignal_t Batman::originatorCountSignal = registerSignal("originatorCount");

Batman::~Batman()
{
    for (auto m : pendingSends)
        cancelAndDelete(m);
    cancelAndDelete(ogmTimer);
    cancelAndDelete(purgeTimer);
}

// ============================================================================
// Provided: initialization, lifecycle, socket handling
// ============================================================================

void Batman::initialize(int stage)
{
    RoutingProtocolBase::initialize(stage);
    if (stage == INITSTAGE_LOCAL) {
        udpPort = par("udpPort");
        ogmInterval = par("ogmInterval");
        ogmJitterPar = &par("ogmJitter");
        ttl = par("ttl");
        windowSize = par("windowSize");
        tqAverageWindow = par("tqAverageWindow");
        hopPenalty = par("hopPenalty");
        tqHysteresis = par("tqHysteresis");
        originatorTimeout = par("originatorTimeout");
        purgeInterval = par("purgeInterval");
        useAsymmetricPenalty = par("useAsymmetricPenalty");
        if (windowSize < 1 || windowSize > 16384)
            throw cRuntimeError("windowSize must be in 1..16384");
        if (tqAverageWindow < 1 || tqAverageWindow > 16384)
            throw cRuntimeError("tqAverageWindow must be in 1..16384");

        // parse "a.b.c.d/len a.b.c.d/len ..."
        std::string s = par("hnaPrefixes").stdstringValue();
        std::replace(s.begin(), s.end(), ',', ' ');
        std::istringstream iss(s);
        std::string tok;
        while (iss >> tok) {
            auto slash = tok.find('/');
            if (slash == std::string::npos)
                throw cRuntimeError("Invalid HNA prefix '%s'", tok.c_str());
            int prefixLen = std::stoi(tok.substr(slash + 1));
            if (prefixLen < 0 || prefixLen > 32)
                throw cRuntimeError("Invalid HNA prefix length in '%s'", tok.c_str());
            ownHna.push_back({Ipv4Address(tok.substr(0, slash).c_str()).getPrefix(prefixLen), prefixLen});
        }

        interfaceTable.reference(this, "interfaceTableModule", true);
        routingTable.reference(this, "routingTableModule", true);
        ogmTimer = new cMessage("ogmTimer", KIND_OGM_TIMER);
        purgeTimer = new cMessage("purgeTimer", KIND_PURGE_TIMER);
        WATCH(ownSeq);
    }
    else if (stage == INITSTAGE_ROUTER_ID_ASSIGNMENT) {
        interface = interfaceTable->findInterfaceByName(par("interface"));
        if (!interface)
            throw cRuntimeError("Unknown interface '%s'", par("interface").stringValue());
    }
}

void Batman::handleStartOperation(LifecycleOperation *operation)
{
    socket.setOutputGate(gate("socketOut"));
    socket.setCallback(this);
    socket.bind(L3Address(), udpPort);
    socket.setBroadcast(true);
    scheduleAfter(uniform(0, ogmInterval.dbl()), ogmTimer);
    scheduleAfter(purgeInterval, purgeTimer);
}

void Batman::handleStopOperation(LifecycleOperation *operation)
{
    clearState();
    socket.close();
}

void Batman::handleCrashOperation(LifecycleOperation *operation)
{
    clearState();
    socket.destroy();
}

void Batman::clearState()
{
    cancelEvent(ogmTimer);
    cancelEvent(purgeTimer);
    for (auto m : pendingSends)
        cancelAndDelete(m);
    pendingSends.clear();
    for (auto& it : originators)
        removeRoutes(it.second);
    originators.clear();
    echoSeqs.clear();
    emit(originatorCountSignal, 0L);
}

void Batman::handleMessageWhenUp(cMessage *msg)
{
    if (msg == ogmTimer) {
        sendOwnOgm();
        scheduleAfter(ogmInterval, ogmTimer);
    }
    else if (msg == purgeTimer) {
        purgeOriginators();
        scheduleAfter(purgeInterval, purgeTimer);
    }
    else if (msg->getKind() == KIND_DELAYED_SEND) {
        auto holder = check_and_cast<BatmanDelayedSend *>(msg);
        pendingSends.erase(holder);
        Packet *packet = check_and_cast<Packet *>(holder->removeOgmPacket());
        emit(controlBytesSentSignal, (long)(packet->getByteLength() + 28)); // + UDP and IPv4 headers
        socket.send(packet);
        delete holder;
    }
    else
        socket.processMessage(msg);
}

void Batman::socketDataArrived(UdpSocket *sock, Packet *packet)
{
    Ipv4Address sender = packet->getTag<L3AddressInd>()->getSrcAddress().toIpv4();
    int ifId = packet->getTag<InterfaceInd>()->getInterfaceId();
    if (ifId == interface->getInterfaceId()) {
        emit(ogmReceivedSignal, 1L);
        processOgm(packet, sender);
    }
    delete packet;
}

void Batman::socketErrorArrived(UdpSocket *sock, Indication *indication)
{
    EV_WARN << "Ignoring UDP error report " << indication->getName() << endl;
    delete indication;
}

Ipv4Address Batman::getSelfAddress() const
{
    return interface->getProtocolData<Ipv4InterfaceData>()->getIPAddress();
}

// Broadcasts an OGM to one-hop neighbors (IP TTL = 1) after the given delay.
void Batman::sendOgm(const Ptr<BatmanOgm>& ogm, simtime_t delay)
{
    Packet *packet = new Packet("BatmanOgm", ogm);
    packet->addTag<InterfaceReq>()->setInterfaceId(interface->getInterfaceId());
    packet->addTag<HopLimitReq>()->setHopLimit(1);
    packet->addTag<L3AddressReq>()->setDestAddress(Ipv4Address::ALLONES_ADDRESS);
    packet->addTag<L4PortReq>()->setDestPort(udpPort);
    auto holder = new BatmanDelayedSend("ogmSend", KIND_DELAYED_SEND);
    holder->setOgmPacket(packet);
    pendingSends.insert(holder);
    scheduleAfter(delay, holder);
}

void Batman::finish()
{
    recordScalar("finalOriginatorCount", (double)originators.size());
}

// ============================================================================
// Protocol logic: YOUR CODE GOES HERE
// Keep the method signatures. Add members to Batman.h as needed.
// ============================================================================

// Q1.1: build and broadcast the node's own OGM (use sendOgm()).
// ownSeq always holds the seqNum of the latest own OGM.
void Batman::sendOwnOgm()
{
    ownSeq++;
    slideEchoWindow();
    Ipv4Address self = getSelfAddress();
    auto ogm = makeShared<BatmanOgm>();
    ogm->setVersion(4);
    ogm->setTtl(ttl);
    ogm->setSeqNum(ownSeq);
    ogm->setOriginator(self);
    ogm->setPrevSender(self);
    ogm->setTq(TQ_MAX);
    if (!ownHna.empty()) {
        ogm->setHnaPrefixArraySize(ownHna.size());
        ogm->setHnaPrefixLengthArraySize(ownHna.size());
        for (size_t i = 0; i < ownHna.size(); i++) {
            ogm->setHnaPrefix(i, ownHna[i].first);
            ogm->setHnaPrefixLength(i, (uint8_t)ownHna[i].second);
        }
        ogm->setChunkLength(ogm->getChunkLength() + B(5 * ownHna.size()));
    }
    sendOgm(ogm, randomJitter());
    emit(ogmSentSignal, 1L);
}

void Batman::dropOgm(int rule)
{
    EV_DETAIL << "OGM dropped by rule " << rule << endl;
    emit(ogmDroppedSignal, (long)rule);
}

// Forget seqNums that fell out of the window of an originator.
// tqBySeq keeps at least tqAverageWindow + 1 entries so averageTq() works for small windows.
void Batman::slideWindow(OriginatorEntry& orig)
{
    int keep = std::max(windowSize, tqAverageWindow + 1);
    auto outside = [&](uint16_t s, int span) { int d = (int16_t)(orig.curSeq - s); return d < 0 || d >= span; };
    for (auto& it : orig.neighbors) {
        auto& m = it.second.tqBySeq;
        for (auto s = m.begin(); s != m.end();)
            s = outside(s->first, keep) ? m.erase(s) : std::next(s);
    }
    for (auto seqs : {&orig.directSeqs, &orig.rebroadcastSeqs})
        for (auto s = seqs->begin(); s != seqs->end();)
            s = outside(*s, windowSize) ? seqs->erase(s) : std::next(s);
}

// Forget echoes of own seqNums that fell out of the window (called when ownSeq advances).
void Batman::slideEchoWindow()
{
    for (auto it = echoSeqs.begin(); it != echoSeqs.end();) {
        auto& echoes = it->second;
        for (auto s = echoes.begin(); s != echoes.end();)
            s = inWindow(*s, ownSeq) ? std::next(s) : echoes.erase(s);
        it = echoes.empty() ? echoSeqs.erase(it) : std::next(it);
    }
}

// RQ: number of N's own OGMs received directly from N within the window.
int Batman::receiveCount(const Ipv4Address& neighbor) const
{
    auto o = originators.find(neighbor);
    return o == originators.end() ? 0 : o->second.directSeqs.size();
}

// EQ: number of own OGMs echoed back by N within the window.
int Batman::echoCount(const Ipv4Address& neighbor) const
{
    auto e = echoSeqs.find(neighbor);
    return e == echoSeqs.end() ? 0 : e->second.size();
}

// Q1.3: TQ_local toward a direct neighbor from RQ and EQ (Q2.2: asymmetric penalty).
// TQ_local = min(1, EQ/RQ) * 255, or 0 if RQ = 0
int Batman::computeLocalTq(const Ipv4Address& neighbor)
{
    int rq = receiveCount(neighbor);
    int eq = echoCount(neighbor);
    int tq = rq == 0 ? 0 : std::min(eq, rq) * TQ_MAX / rq;
    if (useAsymmetricPenalty) {
        // TQ_asym = 255 - 255 * (W - RQ)^3 / W^3
        int64_t w = windowSize, lost = w - rq;
        int tqAsym = TQ_MAX - (int)(TQ_MAX * lost * lost * lost / (w * w * w));
        tq = tq * tqAsym / TQ_MAX;
    }
    EV_DETAIL << "TQ_local to " << neighbor << ": rq=" << rq << " eq=" << eq << " tq=" << tq << endl;
    return tq;
}

// Q1.3: path TQ of one (originator, neighbor) pair, averaged over the
// tqAverageWindow sequence numbers before the newest one (missing = 0).
int Batman::averageTq(const OriginatorEntry& orig, const NeighborEntry& neigh) const
{
    int sum = 0;
    for (int i = 1; i <= tqAverageWindow; i++) {
        auto it = neigh.tqBySeq.find((uint16_t)(orig.curSeq - i));
        if (it != neigh.tqBySeq.end())
            sum += it->second;
    }
    return sum / tqAverageWindow;
}

// Q1.2: receive rules, window update, path TQ, route update, rebroadcast.
// Emit ogmDropped with the rule number whenever an OGM is dropped.
// Flow: drop rules 1-4 -> window update -> path TQ -> route update -> rebroadcast.
void Batman::processOgm(Packet *packet, const Ipv4Address& sender)
{
    const auto& ogm = packet->peekAtFront<BatmanOgm>();
    Ipv4Address self = getSelfAddress();
    Ipv4Address origAddr = ogm->getOriginator();
    uint16_t seq = ogm->getSeqNum();

    // rule 1
    if (ogm->getVersion() != 4 || sender == self) {
        dropOgm(1);
        return;
    }
    // rule 2: own OGM; an echo if the neighbor rebroadcast it straight from us
    if (origAddr == self) {
        if (ogm->getDirectLink() && ogm->getPrevSender() == self && inWindow(seq, ownSeq))
            echoSeqs[sender].insert(seq);
        dropOgm(2);
        return;
    }
    // rule 3
    if (ogm->getPrevSender() == self) {
        dropOgm(3);
        return;
    }
    // rule 4: older than the window, or the same seqNum again from this neighbor
    auto found = originators.find(origAddr);
    bool isNew = found == originators.end();
    if (!isNew && found->second.hasSeq && !seqNewer(seq, found->second.curSeq)) {
        const auto& o = found->second;
        auto n = o.neighbors.find(sender);
        if (!inWindow(seq, o.curSeq) || (n != o.neighbors.end() && n->second.tqBySeq.count(seq))) {
            dropOgm(4);
            return;
        }
    }

    // window update
    OriginatorEntry& orig = originators[origAddr];
    if (isNew)
        emit(originatorCountSignal, (long)originators.size());
    bool isNewSeq = !orig.hasSeq || seqNewer(seq, orig.curSeq);
    if (isNewSeq) {
        orig.hasSeq = true;
        orig.curSeq = seq;
        slideWindow(orig);
    }
    bool hnaChanged = false;
    if (isNewSeq) {
        size_t hnaCount = std::min(ogm->getHnaPrefixArraySize(), ogm->getHnaPrefixLengthArraySize());
        std::vector<std::pair<Ipv4Address, int>> newHna;
        newHna.reserve(hnaCount);
        for (size_t i = 0; i < hnaCount; i++) {
            int len = ogm->getHnaPrefixLength(i);
            if (len >= 0 && len <= 32) {
                std::pair<Ipv4Address, int> entry(ogm->getHnaPrefix(i).getPrefix(len), len);
                if (std::find(newHna.begin(), newHna.end(), entry) == newHna.end())
                    newHna.push_back(entry);
            }
        }
        if (newHna != orig.hna) {
            orig.hna = std::move(newHna);
            hnaChanged = true;
        }
    }
    NeighborEntry& neigh = orig.neighbors[sender];
    neigh.lastSeen = orig.lastSeen = simTime();
    bool fromOrig = sender == origAddr;
    if (fromOrig)
        orig.directSeqs.insert(seq);

    // path TQ and the TQ to forward
    int tqLocal = computeLocalTq(sender);
    int tqPath = ogm->getTq() * tqLocal / TQ_MAX;
    int tqFwd = tqPath * (TQ_MAX - hopPenalty) / TQ_MAX;
    neigh.tqBySeq[seq] = tqPath;
    EV_DETAIL << "TQ to " << origAddr << " via " << sender << ": seq=" << seq << " local=" << tqLocal
              << " path=" << tqPath << " avg=" << averageTq(orig, neigh) << endl;

    Ipv4Address prevNextHop = orig.bestNextHop;
    updateRoute(origAddr, orig);
    if (hnaChanged && orig.bestNextHop == prevNextHop && !orig.bestNextHop.isUnspecified())
        installHnaRoutes(orig);

    // rebroadcast once per seqNum, only from the originator itself or the best next hop
    if (ogm->getTtl() > 1 && (fromOrig || sender == orig.bestNextHop) && orig.rebroadcastSeqs.insert(seq).second) {
        auto fwd = staticPtrCast<BatmanOgm>(ogm->dupShared());
        fwd->setDirectLink(fromOrig);
        fwd->setPrevSender(sender);
        fwd->setTq(tqFwd);
        fwd->setTtl(ogm->getTtl() - 1);
        sendOgm(fwd, randomJitter());
        emit(ogmForwardedSignal, 1L);
    }
}

// Q1.4: select the best next hop (with hysteresis) and install/replace the /32 route.
// The first route, or one whose next hop was purged, is chosen without hysteresis.
void Batman::updateRoute(const Ipv4Address& origAddr, OriginatorEntry& orig)
{
    Ipv4Address best;
    int bestAvg = 0;
    for (const auto& it : orig.neighbors) {
        int avg = averageTq(orig, it.second);
        if (avg > bestAvg) {
            best = it.first;
            bestAvg = avg;
        }
    }

    auto current = orig.neighbors.find(orig.bestNextHop);
    if (current != orig.neighbors.end()) {
        orig.bestTq = averageTq(orig, current->second);
        if (bestAvg <= orig.bestTq || bestAvg - orig.bestTq < tqHysteresis)
            return;
    }
    if (best.isUnspecified()) {
        removeRoutes(orig);
        return;
    }

    bool isNew = orig.route == nullptr;
    orig.bestNextHop = best;
    orig.bestTq = bestAvg;
    if (isNew) {
        orig.route = new Ipv4Route();
        orig.route->setDestination(origAddr);
        orig.route->setNetmask(Ipv4Address::ALLONES_ADDRESS);
        orig.route->setGateway(best);
        orig.route->setInterface(interface);
        orig.route->setSourceType(IRoute::MANET);
        routingTable->addRoute(orig.route);
    }
    else
        orig.route->setGateway(best);
    EV_INFO << "Route to " << origAddr << (isNew ? " added via " : " changed to ") << best << ", tq=" << bestAvg << endl;
    emit(routeChangedSignal, isNew ? 0L : 1L);
    installHnaRoutes(orig);
}

// Q1.4: remove all routes (host route and HNA routes) of an originator.
void Batman::removeRoutes(OriginatorEntry& orig)
{
    for (auto route : orig.hnaRoutes) {
        EV_INFO << "HNA route to " << route->getDestination() << "/" << route->getNetmask().getNetmaskLength() << " removed" << endl;
        routingTable->deleteRoute(route);
    }
    orig.hnaRoutes.clear();
    if (orig.route) {
        routingTable->deleteRoute(orig.route);
        orig.route = nullptr;
        emit(routeChangedSignal, 2L);
    }
    orig.bestNextHop = Ipv4Address();
    orig.bestTq = 0;
}

// Q1.4: called every purgeInterval; drop originators and neighbors not heard
// for originatorTimeout.
void Batman::purgeOriginators()
{
    auto expired = [&](simtime_t lastSeen) { return simTime() - lastSeen > originatorTimeout; };
    size_t oldCount = originators.size();
    for (auto it = originators.begin(); it != originators.end();) {
        OriginatorEntry& orig = it->second;
        if (expired(orig.lastSeen)) {
            EV_INFO << "Originator " << it->first << " timed out" << endl;
            removeRoutes(orig);
            it = originators.erase(it);
            continue;
        }
        for (auto n = orig.neighbors.begin(); n != orig.neighbors.end();)
            n = expired(n->second.lastSeen) ? orig.neighbors.erase(n) : std::next(n);
        if (orig.route && !orig.neighbors.count(orig.bestNextHop))
            updateRoute(it->first, orig);  // the next hop was purged
        ++it;
    }
    if (originators.size() != oldCount)
        emit(originatorCountSignal, (long)originators.size());
}

// Q2.1: install one network route per announced prefix of this originator.
void Batman::installHnaRoutes(OriginatorEntry& orig)
{
    for (auto route : orig.hnaRoutes)
        routingTable->deleteRoute(route);
    orig.hnaRoutes.clear();

    if (orig.bestNextHop.isUnspecified())
        return;

    for (const auto& entry : orig.hna) {
        int prefixLen = entry.second;
        if (prefixLen < 0 || prefixLen > 32)
            continue;
        Ipv4Address netmask = Ipv4Address::makeNetmask(prefixLen);
        Ipv4Address dest = entry.first.doAnd(netmask);
        if (std::find(ownHna.begin(), ownHna.end(), std::make_pair(dest, prefixLen)) != ownHna.end())
            continue;

        auto *route = new Ipv4Route();
        route->setDestination(dest);
        route->setNetmask(netmask);
        route->setGateway(orig.bestNextHop);
        route->setInterface(interface);
        route->setSourceType(IRoute::MANET);
        route->setMetric(TQ_MAX - orig.bestTq);
        routingTable->addRoute(route);
        orig.hnaRoutes.push_back(route);
        EV_INFO << "HNA route to " << dest << "/" << prefixLen << " via " << orig.bestNextHop << endl;
    }
}

} // namespace inet
