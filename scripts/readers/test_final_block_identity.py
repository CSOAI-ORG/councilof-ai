"""Regression controls for final-block identity and cross-operator corroboration.
Synthetic transport; real reader, no network, no new ledger measurements."""
import copy,json,unittest
from pathlib import Path
from scripts.readers import cross_ledger_funds as f
from scripts.readers import cross_ledger_supply as base

ADDR="0x"+"a1"*20
H1="0x"+"11"*32
H2="0x"+"22"*32
R1="0x"+"33"*32
R2="0x"+"44"*32
def abi(s):
    b=s.encode()
    return "0x"+(32).to_bytes(32,"big").hex()+len(b).to_bytes(32,"big").hex()+b.ljust(32,b"\0").hex()

def run(**changes):
    cfg=dict(chain_id=1,pin="finalized",rpc=[("https://primary.invalid","primary"),("https://secondary.invalid",changes.get("second_name","secondary"))])
    a={"number":"0x10","hash":H1,"stateRoot":R1,"timestamp":"0x100"}
    b={"number":"0x11","hash":H2,"stateRoot":R2,"timestamp":"0x101"}
    pinned=0
    def transport(url,body,headers):
        nonlocal pinned
        q=json.loads(body); m=q["method"]; p=q["params"]; second="secondary" in url
        if m=="eth_chainId":
            result=hex(changes.get("second_chain",1) if second else 1)
        elif m=="eth_getBlockByNumber":
            if second:
                result={**b, "number":changes.get("second_number",b["number"]), "hash":changes.get("second_hash",H2),"stateRoot":changes.get("second_root",R2)}
            else:
                pinned+=1
                result=a if pinned==1 else b
        elif m=="eth_getStorageAt":
            result="0x0" # deliberate no matching slot, OPERATOR_API branch
        elif m=="eth_call":
            selector=p[0]["data"]; at_b=p[1]==b["number"] or isinstance(p[1],dict)
            sym=changes.get("second_symbol","RLUSD") if second else changes.get("b_symbol","RLUSD") if at_b else changes.get("a_symbol","RLUSD")
            dec=changes.get("second_decimals",18) if second else changes.get("b_decimals",18) if at_b else 18
            result={base.SEL["symbol"]:abi(sym),base.SEL["name"]:abi("Research Token"),
                    base.SEL["decimals"]:hex(dec),base.SEL["totalSupply"]:hex(changes.get("second_supply",100) if second else 100)}[selector]
        else:
            raise AssertionError(m)
        return 200,json.dumps({"jsonrpc":"2.0","id":1,"result":result}).encode()
    return f.read_evm(base.Client(transport=transport,spacing=0),cfg,[(0,"0")],"ethereum","RLUSD","Ethereum",ADDR)[0]

class FinalBlockIdentity(unittest.TestCase):
    def test_positive(self):
        row=run();self.assertEqual(row["evidence_kind"],"OPERATOR_API");self.assertEqual(row["two_operators_agree"],"true");self.assertEqual(row["supply_base_units"],"100")
    def test_second_state_root_mismatch(self):
        self.assertEqual(run(second_root=R1)["two_operators_agree"],"false")
    def test_second_chain_mismatch(self):
        self.assertEqual(run(second_chain=10)["two_operators_agree"],"false")
    def test_second_symbol_mismatch(self):
        self.assertEqual(run(second_symbol="OTHER")["two_operators_agree"],"false")
    def test_second_decimals_mismatch(self):
        self.assertEqual(run(second_decimals=6)["two_operators_agree"],"false")
    def test_second_block_mismatch(self):
        self.assertEqual(run(second_hash=H1)["two_operators_agree"],"false")
    def test_second_height_mismatch(self):
        self.assertEqual(run(second_number="0x12")["two_operators_agree"],"false")
    def test_second_missing_root(self):
        self.assertEqual(run(second_root=None)["two_operators_agree"],"NOT_TRIED")
    def test_second_supply_mismatch(self):
        self.assertEqual(run(second_supply=101)["two_operators_agree"],"false")
    def test_same_operator_not_independent(self):
        self.assertNotEqual(run(second_name="primary")["two_operators_agree"],"true")
    def test_symbol_drift(self):
        row=run(b_symbol="OTHER");self.assertEqual(row["evidence_kind"],"REJECTED");self.assertIsNone(row["supply_decimal"])
    def test_decimals_drift(self):
        row=run(b_decimals=6);self.assertEqual(row["evidence_kind"],"UNCHECKABLE");self.assertIsNone(row["supply_decimal"])
    def test_discovery_rejected_no_product_supply(self):
        row=run(a_symbol="OTHER");self.assertEqual(row["evidence_kind"],"REJECTED");self.assertIsNone(row["supply_decimal"])
    def test_rejected_not_exported(self):
        rows=[run(a_symbol="OTHER"),run()]
        # Also test a historical rejected row carrying diagnostic supply.
        rows[0]["supply_decimal"]="100"
        result=f.camt053_shape(rows,"2026-12-02")
        self.assertEqual(len(result["rows"]),1)
        self.assertEqual(result["rows"][0]["AddtlStmtInf"],"RLUSD OPERATOR_API")
    def test_uncheckable_not_exported(self):
        row=run();row["evidence_kind"]="UNCHECKABLE"
        self.assertEqual(f.camt053_shape([row],"2026-12-02")["rows"],[])
    def test_unknown_kind_not_exported(self):
        row=run();row["evidence_kind"]="UNKNOWN_NEW_STATE"
        self.assertEqual(f.camt053_shape([row],"2026-12-02")["rows"],[])
if __name__=="__main__": unittest.main()

