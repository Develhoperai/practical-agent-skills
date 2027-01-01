#!/usr/bin/env python3
"""channel-increment-ledger 1.1.0. Offline exact accounting; causal interpretation is external.
No dependencies, network, credentials, generated code, writes or operational budget actions.
"""
import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from datetime import date
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

VERSION = "1.1.0"
MAX_ROWS = 500_000
MAX_BYTES = 192 * 1024 * 1024
MAX_MAGNITUDE = 10 ** 15
ARMS = ("control", "treatment")
COST_FIELDS = ("paid_cents", "net_refund_cents", "tax_cents", "cogs_cents", "shipping_cents", "fees_cents")
ORDER_FIELDS = ("order_id", "arm", "sku", "currency", "sale_date", *COST_FIELDS, "observed_until")
SPEND_FIELDS = ("id", "arm", "currency", "date", "cents")
FLAGS = ("orders_complete", "spend_complete", "variable_costs_complete", "spend_disjoint", "control_validated")
CONFIG_NUMS = ("return_days","control_units","treatment_units","required_surplus_cents","extension_cap_cents","proposed_test_spend_cents")
CONFIG_REQUIRED = {"currency","start","end","as_of", *FLAGS, *CONFIG_NUMS}
CONFIG_OPTIONAL = {"incremental_net_bound_cents","bound_method"}
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
CURRENCY_PATTERN = re.compile(r"[A-Z]{3}")
CONTROL_PATTERN = re.compile(r"[\x00-\x1f\x7f]")
ORDER_KEYS = frozenset(ORDER_FIELDS)
SPEND_KEYS = frozenset(SPEND_FIELDS)
TOTALS = ("paid_cents","refund_cents","tax_cents","cogs_cents","shipping_cents","fees_cents","contribution_cents","spend_cents","net_cents")
class InputError(Exception):
    """Contains stable public reason code only; never source records or paths."""

def need(ok, code):
    if not ok: raise InputError(code)
def obj(v, fields, optional=(), code="INVALID_SCHEMA"):
    need(isinstance(v,dict) and set(fields)<=set(v)<=set(fields)|set(optional),code)
def num(v, code="INVALID_AMOUNT", signed=False):
    need(type(v) is int and (-MAX_MAGNITUDE if signed else 0)<=v<=MAX_MAGNITUDE,code)
    return v
def dt(v):
    need(isinstance(v,str) and bool(DATE_PATTERN.fullmatch(v)), "INVALID_DATE")
    try:return date.fromisoformat(v)
    except ValueError:raise InputError("INVALID_DATE") from None
def string(v,limit=256):
    need(isinstance(v,str) and bool(v.strip()) and len(v)<=limit and not CONTROL_PATTERN.search(v), "INVALID_TEXT")
    return v
def currency(v):
    need(isinstance(v,str) and bool(CURRENCY_PATTERN.fullmatch(v)),"INVALID_CURRENCY")
    return v
def fraction(v):
    v=Fraction(v)
    return {"num":v.numerator,"den":v.denominator}
def receipt():
    return {"schema":"channel-increment-ledger/1","operator_version":VERSION,"decision":"RECONCILE","reason_codes":[],
            "arms":None,"descriptive_delta_cents":None,"interval_net_cents":None,
            "audit":{"order_input_rows":0,"spend_input_rows":0,"order_duplicates":0,"spend_duplicates":0,
                     "order_out_of_window":0,"spend_out_of_window":0},
            "extension_allowed":False,"action_taken":False,"execution_authorized":False}
def reason(out,decision,code):
    return {**out,"decision":decision,"reason_codes":[code]}
def order(r,as_of,parse_date=dt):
    need(isinstance(r,dict) and r.keys()==ORDER_KEYS,"INVALID_ORDER_SCHEMA")
    d=dict(r)
    string(d["order_id"]);string(d["sku"]);currency(d["currency"])
    need(d["arm"] in ARMS,"INVALID_ARM")
    d["sale_date"]=parse_date(d["sale_date"]);d["observed_until"]=parse_date(d["observed_until"])
    need(d["sale_date"]<=d["observed_until"]<=as_of,"ORDER_DATE_INCONSISTENT")
    for k in COST_FIELDS:num(d[k])
    need(d["net_refund_cents"]+d["tax_cents"]<=d["paid_cents"],"REFUND_OR_TAX_EXCEEDS_PAYMENT")
    return d
def expenditure(r,as_of,parse_date=dt):
    need(isinstance(r,dict) and r.keys()==SPEND_KEYS,"INVALID_SPEND_SCHEMA")
    d=dict(r)
    string(d["id"]);currency(d["currency"])
    need(d["arm"] in ARMS,"INVALID_ARM")
    d["date"]=parse_date(d["date"]);need(d["date"]<=as_of,"SPEND_AFTER_AS_OF")
    num(d["cents"])
    return d
def reconcile(payload):
    """Return exact accounting and conditional next decision. All math uses integers/Fraction.
    No inference from missing data or attribution labels; impossible schemas yield no aggregates.
    """
    out=receipt()
    # Cache exactly validated day strings only within this execution. Non-string inputs
    # must fail exactly as in 1.0, before Python attempts to hash them.
    cached_date = lru_cache(maxsize=512)(dt)
    def parse_date(v):
        if not isinstance(v,str):return dt(v)
        return cached_date(v)
    try:
        obj(payload,("config","orders","spend"))
        c=payload["config"]
        obj(c,CONFIG_REQUIRED,CONFIG_OPTIONAL,code="INVALID_CONFIG_SCHEMA")
        cur=currency(c["currency"])
        start,end,as_of=(parse_date(c[k]) for k in ("start","end","as_of"))
        need(start<=end<=as_of,"INVALID_COHORT_WINDOW")
        for field in FLAGS:need(type(c[field]) is bool,"INVALID_ATTESTATION")
        for field in CONFIG_NUMS:num(c[field],"INVALID_CONFIG_NUMBER")
        need(c["control_units"]>0 and c["treatment_units"]>0,"NO_COMPARABLE_EXPOSURE")
        # date difference avoids datetime overflow for large return horizons.
        need((as_of-end).days>=c["return_days"],"COHORT_NOT_MATURE")
        need(all(c[k] is True for k in FLAGS[:-1]),"INCOMPLETE_OR_OVERLAPPING_LEDGER")
        bound=c.get("incremental_net_bound_cents")
        if bound is not None:
            obj(bound,("low","high"),code="INVALID_BOUND_SCHEMA")
            num(bound["low"],"INVALID_BOUND",signed=True);num(bound["high"],"INVALID_BOUND",signed=True)
            need(bound["low"]<=bound["high"],"REVERSED_BOUND")
        method=c.get("bound_method","")
        if method is None:method=""
        need(isinstance(method,str) and len(method)<=4096,"INVALID_BOUND_METHOD")
        order_rows=payload["orders"];spend_rows=payload["spend"]
        need(isinstance(order_rows,list) and isinstance(spend_rows,list),"INVALID_LEDGER_TYPE")
        need(len(order_rows)<=MAX_ROWS and len(spend_rows)<=MAX_ROWS,"ROW_LIMIT_EXCEEDED")
        a=out["audit"];a["order_input_rows"]=len(order_rows);a["spend_input_rows"]=len(spend_rows)
        arms={k:{"units":c[k+"_units"],"orders":0,**{n:0 for n in TOTALS}} for k in ARMS}
        all_orders={}
        for raw in order_rows:
            r=order(raw,as_of,parse_date);key=r["order_id"]
            if key in all_orders:
                need(r==all_orders[key],"CONFLICTING_ORDER_ID")
                a["order_duplicates"]+=1;continue
            all_orders[key]=r
            if not start<=r["sale_date"]<=end:
                a["order_out_of_window"]+=1;continue
            need(r["currency"]==cur,"MIXED_ORDER_CURRENCY")
            need((r["observed_until"]-r["sale_date"]).days>=c["return_days"],"ORDER_NOT_MATURE")
            g=arms[r["arm"]]; g["orders"]+=1
            for f in COST_FIELDS:g["refund_cents" if f=="net_refund_cents" else f]+=r[f]
        all_spend={}
        for raw in spend_rows:
            s=expenditure(raw,as_of,parse_date);key=s["id"]
            if key in all_spend:
                need(s==all_spend[key],"CONFLICTING_SPEND_ID")
                a["spend_duplicates"]+=1;continue
            all_spend[key]=s
            if not start<=s["date"]<=end:
                a["spend_out_of_window"]+=1;continue
            need(s["currency"]==cur,"MIXED_SPEND_CURRENCY")
            arms[s["arm"]]["spend_cents"]+=s["cents"]
        for g in arms.values():
            g["contribution_cents"]=g["paid_cents"]-sum(g[k] for k in ("refund_cents","tax_cents","cogs_cents","shipping_cents","fees_cents"))
            g["net_cents"]=g["contribution_cents"]-g["spend_cents"]
            g["net_per_unit_cents"]=fraction(Fraction(g["net_cents"],g["units"]))
            g["orders_per_unit"]=fraction(Fraction(g["orders"],g["units"]))
        t,k=arms["treatment"],arms["control"]
        delta=Fraction(t["net_cents"])-Fraction(k["net_cents"]*t["units"],k["units"])
        out.update(arms=arms,currency=cur,descriptive_delta_cents=fraction(delta),
                   formula="treatment_net_minus_control_net_times_treatment_units_over_control_units")
        cap=0<c["proposed_test_spend_cents"]<=c["extension_cap_cents"]
        # The interval is NOT computed from aggregate ledgers. A qualified reviewer must attest
        # comparability/interference and the bound's origin. A labelled estimate is not a causal proof.
        credible=c["control_validated"] and bound is not None and bool(method.strip())
        if credible and not (bound["low"]<=delta<=bound["high"]):
            return reason(out,"BOUNDED_TEST" if cap else "HOLD","BOUND_NOT_COMPARABLE_TO_OBSERVED_CONTRAST")
        if not credible:
            return reason(out,"BOUNDED_TEST" if cap else "HOLD","CAUSAL_DESIGN_OR_BOUND_NOT_ATTESTED")
        lo,hi=bound["low"],bound["high"];hurdle=c["required_surplus_cents"]
        out["interval_net_cents"]={"low":lo,"high":hi,"origin":"external_review_attestation_not_derived_here"}
        if hi<=0:return reason(out,"STOP","NONPOSITIVE_UPSIDE")
        if hi<=hurdle:return reason(out,"HOLD","UPPER_BOUND_NOT_ABOVE_REQUIRED_SURPLUS")
        if lo>hurdle:
            return reason(out,"BOUNDED_EXTENSION" if cap else "HOLD","LOWER_BOUND_ABOVE_HURDLE_WITH_CAP" if cap else "NO_VALID_NEXT_SPEND_CAP")
        return reason(out,"BOUNDED_TEST" if cap else "HOLD","NET_INTERVAL_CROSSES_DECISION_THRESHOLD")
    except InputError as exc:
        return reason(receipt(),"RECONCILE",str(exc))

def pairs(items):
    # The JSON parser must not silently retain the last of two duplicate keys.
    d={}
    for k,v in items:
        need(k not in d,"DUPLICATE_JSON_KEY")
        d[k]=v
    return d
def no_constant(_):raise InputError("NONFINITE_OR_NONINTEGER_JSON")
def small_file(path):
    p=Path(path)
    need(p.is_file() and p.stat().st_size<=MAX_BYTES,"FILE_NOT_REGULAR_OR_TOO_LARGE")
    return p
def read_json(path):
    with small_file(path).open("r",encoding="utf-8-sig") as f:
        return json.load(f,object_pairs_hook=pairs,parse_constant=no_constant)
def read_csv(path,cols,numbers):
    with small_file(path).open("r",encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f,strict=True)
        need(reader.fieldnames is not None and len(reader.fieldnames)==len(cols) and set(reader.fieldnames)==set(cols),"INVALID_CSV_HEADER")
        rows=[]
        for row in reader:
            need(len(rows)<MAX_ROWS and set(row)==set(cols) and all(isinstance(v,str) for v in row.values()),"INVALID_CSV_ROW_OR_LIMIT")
            for k in numbers:
                need(bool(re.fullmatch(r"[0-9]{1,16}",row[k])),"INVALID_CSV_INTEGER")
                row[k]=int(row[k])
            rows.append(row)
        return rows
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--json");p.add_argument("--config");p.add_argument("--orders");p.add_argument("--spend")
    a=p.parse_args(argv)
    try:
        need(bool(a.json and not (a.config or a.orders or a.spend)) or bool(not a.json and a.config and a.orders and a.spend),"INVALID_INPUT_MODE")
        if a.json:payload=read_json(a.json)
        else:payload={"config":read_json(a.config),"orders":read_csv(a.orders,ORDER_FIELDS,COST_FIELDS),"spend":read_csv(a.spend,SPEND_FIELDS,("cents",))}
        out=reconcile(payload)
        print(json.dumps(out,ensure_ascii=False,sort_keys=True,allow_nan=False))
        return 0
    except InputError as exc:
        out=reason(receipt(),"RECONCILE",str(exc))
    except (OSError,ValueError,TypeError,UnicodeError,csv.Error,RecursionError):
        out=reason(receipt(),"RECONCILE","INVALID_OR_UNREADABLE_INPUT")
    print(json.dumps(out,ensure_ascii=False,sort_keys=True,allow_nan=False))
    return 2
if __name__=="__main__":
    sys.exit(main())
