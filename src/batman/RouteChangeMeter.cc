#include "inet/common/INETDefs.h"
#include "inet/common/Simsignals.h"
#include "inet/networklayer/ipv4/IIpv4RoutingTable.h"
#include "inet/networklayer/ipv4/Ipv4Route.h"

namespace inet {

class RouteChangeMeter : public cSimpleModule, public cListener
{
  protected:
    simsignal_t changesSignal = registerSignal("routeTableChanges");
    simsignal_t addedSignal = registerSignal("routeTableAdded");
    simsignal_t modifiedSignal = registerSignal("routeTableModified");
    simsignal_t deletedSignal = registerSignal("routeTableDeleted");

    virtual void initialize() override
    {
        auto *sys = getSimulation()->getSystemModule();
        sys->subscribe(routeAddedSignal, this);
        sys->subscribe(routeChangedSignal, this);
        sys->subscribe(routeDeletedSignal, this);
    }

    using cListener::receiveSignal;

    // Batman's own routeChanged signal (a number) shares its name with INET's; ignore it.
    virtual void receiveSignal(cComponent *source, simsignal_t id, intval_t value, cObject *details) override {}

    virtual void receiveSignal(cComponent *source, simsignal_t id, cObject *obj, cObject *details) override
    {
        if (dynamic_cast<IIpv4RoutingTable *>(source) == nullptr)
            return;

        const auto *route = dynamic_cast<const Ipv4Route *>(obj);
        if (route == nullptr)
            return;

        auto srcType = route->getSourceType();
        if (srcType != IRoute::MANET && srcType != IRoute::MANET2)
            return;

        emit(changesSignal, 1L);
        if (id == routeAddedSignal)
            emit(addedSignal, 1L);
        else if (id == routeChangedSignal)
            emit(modifiedSignal, 1L);
        else if (id == routeDeletedSignal)
            emit(deletedSignal, 1L);
    }

    virtual void handleMessage(cMessage *msg) override { throw cRuntimeError("No messages expected"); }

  public:
    virtual ~RouteChangeMeter()
    {
        if (auto *sys = getSimulation()->getSystemModule()) {
            sys->unsubscribe(routeAddedSignal, this);
            sys->unsubscribe(routeChangedSignal, this);
            sys->unsubscribe(routeDeletedSignal, this);
        }
    }
};

Define_Module(RouteChangeMeter);

} // namespace inet