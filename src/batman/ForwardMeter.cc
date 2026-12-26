#include <cstdlib>

#include "inet/common/INETDefs.h"
#include "inet/networklayer/ipv4/Ipv4.h"

namespace inet {

class ForwardMeter : public cSimpleModule
{
  protected:
    // Records numForwarded (a WATCH in INET) of every Ipv4 module below parent.
    void recordBelow(cModule *parent)
    {
        for (cModule::SubmoduleIterator it(parent); !it.end(); ++it) {
            if (dynamic_cast<Ipv4 *>(*it)) {
                if (cObject *watch = (*it)->findObject("numForwarded", false))
                    (*it)->recordScalar("numForwarded", std::atof(watch->str().c_str()));
            }
            else
                recordBelow(*it);
        }
    }

    virtual void finish() override { recordBelow(getSimulation()->getSystemModule()); }
    virtual void handleMessage(cMessage *msg) override { throw cRuntimeError("No messages expected"); }
};

Define_Module(ForwardMeter);

} // namespace inet
