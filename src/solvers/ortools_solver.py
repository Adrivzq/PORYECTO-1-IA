from __future__ import annotations

import math

import numpy as np
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from ..instance import Instance

DIST_SCALE = 1000
TIME_SCALE = 60


def max_vehicles(inst: Instance) -> int:
    ratio = np.max(inst.demand.sum(axis=0) / np.maximum(inst.capacity, 1.0))
    return int(min(inst.n, math.ceil(ratio * 1.6) + 4))


def vehicle_counts(inst: Instance) -> tuple:
    # Upper bounds on refrigerated and conventional trucks the model may use
    if not inst.mixed:
        return max_vehicles(inst), 0
    orders = inst.demand[1:]
    cold = orders[:, 1:].sum(axis=1) > 0
    n_cold, n_plain = int(cold.sum()), int((~cold).sum())
    ratio_cold = np.max(orders[cold].sum(axis=0) / np.maximum(inst.capacity, 1.0)) if n_cold else 0.0
    ratio_plain = orders[~cold, 0].sum() / inst.conv_capacity if n_plain else 0.0
    n_ref = min(n_cold, math.ceil(ratio_cold * 1.6) + 4) if n_cold else 0
    n_conv = min(n_plain, math.ceil(ratio_plain * 1.6) + 4) if n_plain else 0
    return n_ref, n_conv


def solve_ortools(inst: Instance, time_limit_s: float = 10.0, vehicles: int | None = None) -> list:
    if inst.n == 0:
        return []
    n_ref, n_conv = vehicle_counts(inst)
    if vehicles:
        n_ref = vehicles
    n_vehicles = n_ref + n_conv
    manager = pywrapcp.RoutingIndexManager(inst.n + 1, n_vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    dist = np.rint(inst.dist * DIST_SCALE).astype(np.int64)
    service = int(round(inst.params.service_hours * TIME_SCALE))
    travel = np.rint(inst.travel * TIME_SCALE).astype(np.int64)

    def distance_cb(i, j):
        return int(dist[manager.IndexToNode(i), manager.IndexToNode(j)])

    # Conventional trucks are cheaper per km than refrigerated ones; the first n_ref vehicles are refrigerated
    factor = inst.params.refrigerated_cost_factor if inst.mixed else 1.0
    transit = routing.RegisterTransitCallback(distance_cb)
    transit_conv = routing.RegisterTransitCallback(lambda i, j: int(round(distance_cb(i, j) / factor)))
    fixed = int(inst.params.trip_fixed_km * DIST_SCALE)
    for vehicle in range(n_vehicles):
        conventional = vehicle >= n_ref
        routing.SetArcCostEvaluatorOfVehicle(transit_conv if conventional else transit, vehicle)
        routing.SetFixedCostOfVehicle(int(fixed / factor) if conventional else fixed, vehicle)

    # One capacity dimension per compartment (ambient / chilled / frozen)
    for k, name in enumerate(inst.compartments):
        column = np.rint(inst.demand[:, k]).astype(np.int64)

        def demand_cb(i, column=column):
            return int(column[manager.IndexToNode(i)])

        cb = routing.RegisterUnaryTransitCallback(demand_cb)
        limits = [int(inst.capacity[k])] * n_ref + [int(inst.conv_capacity) if k == 0 else 0] * n_conv
        routing.AddDimensionWithVehicleCapacity(cb, 0, limits, True, f"cap_{name}")

    horizon = int(np.ceil(inst.deadline[1:].max() * TIME_SCALE)) + 10 * 24 * TIME_SCALE

    def time_cb(i, j):
        a = manager.IndexToNode(i)
        return int(travel[a, manager.IndexToNode(j)] + (service if a != 0 else 0))

    time_cb_index = routing.RegisterTransitCallback(time_cb)
    routing.AddDimension(time_cb_index, horizon, horizon, False, "time")
    time_dim = routing.GetDimensionOrDie("time")

    # Zero-transit dimension: every node of a route shares the departure time, which must be
    # later than the manufacturing end of every order carried by that vehicle
    zero_cb = routing.RegisterTransitCallback(lambda i, j: 0)
    routing.AddDimension(zero_cb, 0, horizon, False, "departure")
    depart_dim = routing.GetDimensionOrDie("departure")

    for node in range(1, inst.n + 1):
        index = manager.NodeToIndex(node)
        time_dim.CumulVar(index).SetRange(0, int(math.floor(inst.deadline[node] * TIME_SCALE)))
        depart_dim.CumulVar(index).SetRange(int(math.ceil(inst.ready[node] * TIME_SCALE)), horizon)
    for vehicle in range(n_vehicles):
        routing.solver().Add(
            time_dim.CumulVar(routing.Start(vehicle)) == depart_dim.CumulVar(routing.Start(vehicle))
        )
        routing.AddVariableMinimizedByFinalizer(time_dim.CumulVar(routing.Start(vehicle)))

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromMilliseconds(int(time_limit_s * 1000))

    solution = routing.SolveWithParameters(params)
    if solution is None:
        return []
    routes = []
    for vehicle in range(n_vehicles):
        index = routing.Start(vehicle)
        route = []
        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            if node != 0:
                route.append(node)
            index = solution.Value(routing.NextVar(index))
        if route:
            routes.append(route)
    return routes
