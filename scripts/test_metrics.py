#!/usr/bin/env python3
"""Unit tests for scripts/metrics.py (Issue #9)."""

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_config
import metrics


class TestMetrics(unittest.TestCase):
    def test_pdr_and_overhead(self):
        meta = pd.DataFrame({
            "run": ["r1"],
            "numHosts": [10],
            "effective_duration_s": [270.0],
        })
        scalars = pd.DataFrame([
            {"run": "r1", "module": "Q3_Mesh.host[0].app[0]", "name": "packetSent:count", "value": 1000.0},
            {"run": "r1", "module": "Q3_Mesh.host[1].app[0]", "name": "packetSent:count", "value": 1000.0},
            {"run": "r1", "module": "Q3_Mesh.host[5].app[0]", "name": "packetReceived:count", "value": 800.0},
            {"run": "r1", "module": "Q3_Mesh.host[6].app[0]", "name": "packetReceived:count", "value": 700.0},
            {"run": "r1", "module": "Q3_Mesh.host[5].app[0]", "name": "packetReceived:sum(packetBytes)", "value": 409600.0},
            {"run": "r1", "module": "Q3_Mesh.host[6].app[0]", "name": "packetReceived:sum(packetBytes)", "value": 358400.0},
            {"run": "r1", "module": "Q3_Mesh.overheadMeter", "name": "routingControlBytes:sum", "value": 27000.0},
            {"run": "r1", "module": "Q3_Mesh.overheadMeter", "name": "routingControlPackets:count", "value": 300.0},
        ])
        pdr_df = metrics.compute_pdr(meta, scalars)
        self.assertAlmostEqual(pdr_df.loc["r1", "pdr"], 0.75)

        oh_df = metrics.compute_overhead(meta, scalars)
        self.assertAlmostEqual(oh_df.loc["r1", "overhead_bps"], 100.0)
        self.assertAlmostEqual(oh_df.loc["r1", "overhead_bps_per_node"], 10.0)
        self.assertAlmostEqual(oh_df.loc["r1", "norm_overhead"], 27000.0 / 768000.0)

    def test_weighted_mean_delay(self):
        meta = pd.DataFrame({"run": ["r1"]})
        stats = pd.DataFrame([
            {"run": "r1", "module": "Q3_Mesh.host[5].app[0]", "name": "endToEndDelay:histogram", "count": 1000.0, "mean": 0.010},
            {"run": "r1", "module": "Q3_Mesh.host[6].app[0]", "name": "endToEndDelay:histogram", "count": 10.0, "mean": 0.500},
        ])
        res = metrics.compute_mean_delay(meta, stats)
        expected_ms = ((1000.0 * 0.010 + 10.0 * 0.500) / 1010.0) * 1000.0
        self.assertAlmostEqual(res.loc["r1"], expected_ms, places=6)

    def test_convergence_time_state_sweep(self):
        meta = pd.DataFrame({
            "run": ["converged", "dip_then_converge", "incomplete"],
            "network": ["Q1_Chain", "Q1_Chain", "Q1_Chain"],
        })
        rows = []
        # Run 1: all 6 nodes reach 5 by t = 4.2
        for i, t_done in enumerate([2.0, 2.5, 3.0, 3.5, 4.0, 4.2]):
            rows.append({
                "run": "converged",
                "module": f"Q1_Chain.node[{i}].batman",
                "name": "originatorCount:vector",
                "times": np.array([1.0, t_done]),
                "values": np.array([2.0, 5.0]),
            })
        # Run 2: node[0] hits 5 at 2.0, dips to 4 at 3.5, recovers at 6.0 while node[5] hits 5 at 4.5
        rows.append({
            "run": "dip_then_converge",
            "module": "Q1_Chain.node[0].batman",
            "name": "originatorCount:vector",
            "times": np.array([2.0, 3.5, 6.0]),
            "values": np.array([5.0, 4.0, 5.0]),
        })
        for i in range(1, 6):
            rows.append({
                "run": "dip_then_converge",
                "module": f"Q1_Chain.node[{i}].batman",
                "name": "originatorCount:vector",
                "times": np.array([4.5]),
                "values": np.array([5.0]),
            })
        # Run 3: only 5 nodes report -> 6th never converged -> NaN
        for i in range(5):
            rows.append({
                "run": "incomplete",
                "module": f"Q1_Chain.node[{i}].batman",
                "name": "originatorCount:vector",
                "times": np.array([2.0]),
                "values": np.array([5.0]),
            })

        vecs = pd.DataFrame(rows)
        res = metrics.compute_convergence_time(meta, vecs)
        self.assertAlmostEqual(res.loc["converged"], 4.2)
        self.assertAlmostEqual(res.loc["dip_then_converge"], 6.0)
        self.assertTrue(np.isnan(res.loc["incomplete"]))

    def test_route_convergence_counts_adds_and_removes(self):
        meta = pd.DataFrame({"run": ["r1"], "network": ["Q2_Asymmetric"]})  # 3 nodes
        vecs = pd.DataFrame([
            {"run": "r1", "module": f"Q2_Asymmetric.node[{i}].batman", "name": "routeChanged:vector",
             "times": np.array(times), "values": np.array(values)}
            for i, (times, values) in enumerate([
                ([1.0, 2.0], [0.0, 0.0]),                      # 2 routes at 2.0
                ([1.0, 1.5, 6.0], [0.0, 1.0, 0.0]),            # a change is not a new route: 2 routes at 6.0
                ([1.0, 2.0, 3.0, 7.0], [0.0, 0.0, 2.0, 0.0]),  # loses one at 3.0, back at 7.0
            ])
        ])
        res = metrics.compute_route_convergence_time(meta, vecs)
        self.assertAlmostEqual(res.loc["r1"], 7.0)

    def test_recovery_time_edge_cases(self):
        meta = pd.DataFrame({"run": ["r1"]})
        pre = np.arange(110.0, 120.05, 0.1)

        # Flow 0: unaffected (continues every 0.1s through 130s)
        f0 = np.arange(110.0, 130.0, 0.1)
        # Flow 1: affected, clean break at 120.0, recovers at 124.2 (recovery = 4.2s)
        f1 = np.concatenate([pre, np.arange(124.2, 130.0, 0.1)])
        # Flow 2: affected, 1 in-flight packet at 120.02, then blackout until 128.6 (recovery = 8.6s)
        f2 = np.concatenate([pre, np.array([120.02]), np.arange(128.6, 135.0, 0.1)])
        # Flow 3: affected, never recovers after 120.01
        f3 = np.concatenate([pre, np.array([120.01])])
        # Flow 4: already dead before 110s -> ignored
        f4 = np.arange(30.0, 40.0, 0.1)
        # Flow 5: outage starts at 119.0, before the failure -> ignored
        f5 = np.concatenate([np.arange(110.0, 119.0, 0.1), np.arange(130.0, 135.0, 0.1)])

        vecs = pd.DataFrame([
            {"run": "r1", "module": f"Q3_Mesh.host[{5+i}].app[0]", "name": "endToEndDelay:vector", "times": arr, "values": np.full_like(arr, 0.01)}
            for i, arr in enumerate([f0, f1, f2, f3, f4, f5])
        ])
        res = metrics.compute_recovery_time(meta, vecs, failure_time=120.0)
        self.assertEqual(res.loc["r1", "affected_flows"], 3.0)
        self.assertEqual(res.loc["r1", "recovered_flows"], 2.0)
        self.assertAlmostEqual(res.loc["r1", "recovery_time_s"], (4.2 + 8.6) / 2.0, places=5)
        self.assertAlmostEqual(res.loc["r1", "recovery_time_max_s"], 8.6, places=5)

    def test_recovery_time_ignores_baseline_outages(self):
        pre = np.arange(110.0, 120.05, 0.1)
        broken = np.concatenate([pre, np.arange(123.0, 130.0, 0.1)])
        steady = np.arange(110.0, 130.0, 0.1)

        def flows(run, arrays):
            return pd.DataFrame([
                {"run": run, "module": f"Q3_Mesh.host[{5+i}].app[0]", "name": "endToEndDelay:vector",
                 "times": a, "values": np.full_like(a, 0.01)} for i, a in enumerate(arrays)])

        meta = pd.DataFrame({"run": ["f"], "router": ["AODV"], "repetition": [0]})
        base_meta = pd.DataFrame({"run": ["b"], "router": ["AODV"], "repetition": [0]})
        # Flow 0 breaks only in the failure run, flow 1 breaks in both
        res = metrics.compute_recovery_time(
            meta, flows("f", [broken, broken]), baseline=(base_meta, flows("b", [steady, broken])))
        self.assertEqual(res.loc["f", "affected_flows"], 1.0)
        self.assertAlmostEqual(res.loc["f", "recovery_time_s"], 3.0, places=5)

    def test_route_changes_per_node_per_min(self):
        meta = pd.DataFrame({
            "run": ["bat", "dsdv", "aodv"],
            "router": ["B.A.T.M.A.N.", "DSDV", "AODV"],
            "numHosts": [10, 10, 10],
            "effective_duration_s": [270.0, 270.0, 270.0],  # 4.5 min -> 45 node-min
        })
        scalars = pd.DataFrame([
            {"run": "bat", "module": "Q3_Mesh.host[0].batman", "name": "routeChanged:count", "value": 45.0},
            {"run": "bat", "module": "Q3_Mesh.host[1].batman", "name": "routeChanged:count", "value": 45.0},
            {"run": "dsdv", "module": "Q3_Mesh.routeChangeMeter", "name": "routeTableChanges:count", "value": 900.0},
            {"run": "dsdv", "module": "Q3_Mesh.routeChangeMeter", "name": "routeTableAdded:count", "value": 450.0},
            {"run": "dsdv", "module": "Q3_Mesh.routeChangeMeter", "name": "routeTableModified:count", "value": 0.0},
            {"run": "dsdv", "module": "Q3_Mesh.routeChangeMeter", "name": "routeTableDeleted:count", "value": 450.0},
            {"run": "aodv", "module": "Q3_Mesh.routeChangeMeter", "name": "routeTableChanges:count", "value": 120.0},
        ])
        res = metrics.compute_route_changes(meta, scalars)
        self.assertAlmostEqual(res.loc["bat", "route_changes_per_node_min"], 2.0)
        self.assertAlmostEqual(res.loc["dsdv", "route_changes_per_node_min"], 20.0)
        self.assertTrue(np.isnan(res.loc["aodv", "route_changes_per_node_min"]))

    def test_merge_static_mobility_point(self):
        mob_meta = pd.DataFrame({
            "run": ["mob-aodv-2", "mob-aodv-5", "mob-dsdv-10", "mob-dsdv-20"],
            "router": ["AODV", "AODV", "DSDV", "DSDV"],
            "maxSpeed": [2, 5, 10, 20],
            "effective_duration_s": [270.0, 270.0, 270.0, 270.0],
        })
        mob_meta.attrs["itervar_cols"] = ["router", "maxSpeed"]
        mob_scalars = pd.DataFrame([
            {"run": "mob-aodv-2", "module": "Q3_Mesh.host[0].app[0]", "name": "packetSent:count", "value": 100.0},
            {"run": "mob-aodv-5", "module": "Q3_Mesh.host[0].app[0]", "name": "packetSent:count", "value": 100.0},
            {"run": "mob-dsdv-10", "module": "Q3_Mesh.host[0].app[0]", "name": "packetSent:count", "value": 100.0},
            {"run": "mob-dsdv-20", "module": "Q3_Mesh.host[0].app[0]", "name": "packetSent:count", "value": 100.0},
        ])
        mob_stats = pd.DataFrame([
            {"run": "mob-aodv-2", "type": "histogram", "module": "Q3_Mesh.host[5].app[0]",
             "name": "endToEndDelay:histogram", "count": 100.0, "mean": 0.01},
        ])

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            # 1. Missing density CSV should warn and return original frames unchanged
            m_miss, sc_miss, st_miss = analyze_config.merge_static_mobility_point(
                mob_meta, mob_scalars, mob_stats, tmp / "missing.csv"
            )
            self.assertEqual(len(m_miss), 4)
            self.assertEqual(sorted(m_miss["maxSpeed"].tolist()), [2, 5, 10, 20])
            self.assertEqual(len(sc_miss), 4)
            self.assertEqual(len(st_miss), 1)

            # 2. Valid density CSV with numHosts in {10, 30} should merge only numHosts == 30 as maxSpeed == 0
            density_rows = [
                # Run with numHosts=10 (should be ignored)
                {"run": "den-aodv-10", "type": "runattr", "module": "", "name": "", "attrname": "configname", "attrvalue": "Q3_Density", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-10", "type": "itervar", "module": "", "name": "", "attrname": "router", "attrvalue": '"inet.node.aodv.AodvRouter"', "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-10", "type": "itervar", "module": "", "name": "", "attrname": "numHosts", "attrvalue": "10", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-10", "type": "config", "module": "", "name": "", "attrname": "sim-time-limit", "attrvalue": "300s", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-10", "type": "config", "module": "", "name": "", "attrname": "warmup-period", "attrvalue": "30s", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-10", "type": "scalar", "module": "Q3_Mesh.host[0].app[0]", "name": "packetSent:count", "attrname": "", "attrvalue": "", "value": 50.0, "count": np.nan, "mean": np.nan},
                # AODV numHosts=30 (should be merged as maxSpeed=0)
                {"run": "den-aodv-30", "type": "runattr", "module": "", "name": "", "attrname": "configname", "attrvalue": "Q3_Density", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-30", "type": "itervar", "module": "", "name": "", "attrname": "router", "attrvalue": '"inet.node.aodv.AodvRouter"', "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-30", "type": "itervar", "module": "", "name": "", "attrname": "numHosts", "attrvalue": "30", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-30", "type": "config", "module": "", "name": "", "attrname": "sim-time-limit", "attrvalue": "300s", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-30", "type": "config", "module": "", "name": "", "attrname": "warmup-period", "attrvalue": "30s", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-30", "type": "scalar", "module": "Q3_Mesh.host[0].app[0]", "name": "packetSent:count", "attrname": "", "attrvalue": "", "value": 200.0, "count": np.nan, "mean": np.nan},
                {"run": "den-aodv-30", "type": "histogram", "module": "Q3_Mesh.host[5].app[0]", "name": "endToEndDelay:histogram", "attrname": "", "attrvalue": "", "value": np.nan, "count": 200.0, "mean": 0.02},
                # DSDV numHosts=30 (should be merged as maxSpeed=0)
                {"run": "den-dsdv-30", "type": "runattr", "module": "", "name": "", "attrname": "configname", "attrvalue": "Q3_Density", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-dsdv-30", "type": "itervar", "module": "", "name": "", "attrname": "router", "attrvalue": '"inet.node.dsdv.DsdvRouter"', "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-dsdv-30", "type": "itervar", "module": "", "name": "", "attrname": "numHosts", "attrvalue": "30", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-dsdv-30", "type": "config", "module": "", "name": "", "attrname": "sim-time-limit", "attrvalue": "300s", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-dsdv-30", "type": "config", "module": "", "name": "", "attrname": "warmup-period", "attrvalue": "30s", "value": np.nan, "count": np.nan, "mean": np.nan},
                {"run": "den-dsdv-30", "type": "scalar", "module": "Q3_Mesh.host[0].app[0]", "name": "packetSent:count", "attrname": "", "attrvalue": "", "value": 250.0, "count": np.nan, "mean": np.nan},
            ]
            density_csv = tmp / "Q3_Density_scalars.csv"
            pd.DataFrame(density_rows).to_csv(density_csv, index=False)

            m_ok, sc_ok, st_ok = analyze_config.merge_static_mobility_point(
                mob_meta, mob_scalars, mob_stats, density_csv
            )
            self.assertEqual(len(m_ok), 6)
            self.assertEqual(sorted(m_ok["maxSpeed"].unique().tolist()), [0, 2, 5, 10, 20])
            self.assertTrue(pd.api.types.is_numeric_dtype(m_ok["maxSpeed"]))
            self.assertNotIn("den-aodv-10", set(m_ok["run"]))
            self.assertEqual(set(m_ok[m_ok["maxSpeed"] == 0]["router"]), {"AODV", "DSDV"})
            # Original 2, 5, 10, 20 rows untouched
            orig_part = m_ok[m_ok["maxSpeed"] > 0].set_index("run")
            self.assertEqual(orig_part.loc["mob-aodv-2", "maxSpeed"], 2)
            self.assertEqual(orig_part.loc["mob-dsdv-20", "maxSpeed"], 20)
            # Scalars and stats filtered to matched 30-node runs only
            self.assertEqual(len(sc_ok), 6)
            self.assertNotIn("den-aodv-10", set(sc_ok["run"]))
            self.assertEqual(len(st_ok), 2)

            # 3. Calling merge a second time should not duplicate already-merged runs
            m_dup, sc_dup, st_dup = analyze_config.merge_static_mobility_point(
                m_ok, sc_ok, st_ok, density_csv
            )
            self.assertEqual(len(m_dup), 6)
            self.assertEqual(len(sc_dup), 6)
            self.assertEqual(len(st_dup), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)