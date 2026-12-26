package batman_hw.batman;

//
// Network-level helper. At the end of a run it records the numForwarded counter of
// every ipv4.ip module as a scalar, used to find the busiest relay for Q3_Failure.
//
simple ForwardMeter
{
    parameters:
        @class(inet::ForwardMeter);
        @display("i=block/cogwheel");
}
