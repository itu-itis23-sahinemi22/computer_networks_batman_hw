package batman_hw.batman;

//
// Network-level listener that counts IPv4 routing table changes
// (routeAdded, routeChanged, routeDeleted) across all nodes in Q3_Mesh.
// Used for DSDV route-change metrics without modifying INET or provided names.
//
simple RouteChangeMeter
{
    parameters:
        @class(inet::RouteChangeMeter);
        @display("i=block/cogwheel");
        @signal[routeTableChanges](type=long);
        @signal[routeTableAdded](type=long);
        @signal[routeTableModified](type=long);
        @signal[routeTableDeleted](type=long);
        @statistic[routeTableChanges](record=count,vector);
        @statistic[routeTableAdded](record=count);
        @statistic[routeTableModified](record=count);
        @statistic[routeTableDeleted](record=count);
}