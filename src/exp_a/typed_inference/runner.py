"""One-command revised typed-calculus benchmark."""
from __future__ import annotations
import argparse,csv,hashlib,json,platform
from pathlib import Path
from time import perf_counter
from collections import Counter
from .cases import curate,generated
from .mutations import mutants
from .calculus import validate,qualify,minimal_portfolios,derive_obligations
from .semantic_oracle import semantic_verdict,reference_portfolios
from .scaling import campaign


def dump_json(p,data):
    Path(p).write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+'\n')


def csv_write(p,rows):
    if not rows:return
    with open(p,'w',newline='') as f:
        fields=list(dict.fromkeys(k for row in rows for k in row))
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='raise');w.writeheader();w.writerows(rows)


def run(output,reps=8,skip_scaling=False):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    cases=curate()+generated(repetitions=reps)+mutants()
    with (out/'typed_cases.jsonl').open('w') as f:
        for c in cases:
            export={k:v for k,v in c.items() if k not in ('declared_expected_verdict','expected')}
            f.write(json.dumps(export,sort_keys=True)+'\n')
    expected={c['id']:c.get('declared_expected_verdict',c.get('expected')) for c in cases if c.get('declared_expected_verdict',c.get('expected'))}
    dump_json(out/'author_expected_labels.json',expected)
    rows=[];details=[]
    for case in cases:
        validate(case)
        t=perf_counter(); actual=qualify(case); planner_s=perf_counter()-t
        t=perf_counter(); gold=semantic_verdict(case);reference_s=perf_counter()-t
        portfolios=minimal_portfolios(case)
        gold_plans=reference_portfolios(case)
        oracle_sets=[set(p['actions']) for p in gold_plans['portfolios']]
        planner_sets=[set(p['actions']) for p in portfolios['portfolios']]
        necessary=set.intersection(*oracle_sets) if oracle_sets else set()
        found_necessary=set.intersection(*planner_sets) if planner_sets else set()
        booleans={'status_match':actual['verdict']==gold,
                  'portfolios_match':portfolios['portfolios']==gold_plans['portfolios'],
                  'author_label_match': expected.get(case['id'],gold)==gold}
        row={'case_id':case['id'],'family':case['family'],'planner_verdict':actual['verdict'],
             'semantic_oracle_verdict':gold,'false_positive':actual['verdict']=='model_relative_supported' and gold!='model_relative_supported',
             'false_negative':gold=='model_relative_supported' and actual['verdict']!='model_relative_supported',
             'planner_seconds':planner_s,'oracle_seconds':reference_s,'portfolio_seconds':portfolios['planner_seconds'],
             'oracle_portfolio_seconds':gold_plans['reference_seconds'],
             'n_actions':len(case['actions']),'n_scope_atoms':len(case['scope_atoms']),
             'n_branches':len(case['branches']),'n_min_portfolios':len(portfolios['portfolios']),
             'independent_necessary_action_count':len(necessary),
             'missed_necessary_actions':len(necessary-found_necessary),
             **booleans}
        rows.append(row)
        details.append({'case_id':case['id'],'derived_obligations':derive_obligations(case),
                        'planner_portfolios':portfolios['portfolios'],'reference_portfolios':gold_plans['portfolios'],
                        'diagnostic_blockers':actual['blockers']})
    csv_write(out/'typed_results.csv',rows)
    with (out/'typed_obligation_graphs.jsonl').open('w') as f:
        for obj in details:f.write(json.dumps(obj,sort_keys=True)+'\n')
    scaling=campaign() if not skip_scaling else []
    if scaling:csv_write(out/'scaling_multiaxis.csv',scaling)
    summary={'n_cases':len(rows),'by_family':dict(Counter(r['family'] for r in rows)),
             'status_agreement':sum(r['status_match'] for r in rows),
             'portfolio_agreement':sum(r['portfolios_match'] for r in rows),
             'author_expected_label_agreement':sum(r['author_label_match'] for r in rows),
             'false_positive_claim_qualifications':sum(r['false_positive'] for r in rows),
             'missed_supported_claims':sum(r['false_negative'] for r in rows),
             'missed_independently_necessary_actions':sum(r['missed_necessary_actions'] for r in rows),
             'cases_with_joint_action_portfolios':sum(any(len(p['actions'])>1 for p in d['planner_portfolios']) for d in details),
             'scaling_completed':sum(r['status']=='completed' for r in scaling),
             'scaling_censored':sum(r['status']=='timeout_censored' for r in scaling),
             'python_version':platform.python_version(),
             'case_sha256':hashlib.sha256((out/'typed_cases.jsonl').read_bytes()).hexdigest()}
    dump_json(out/'summary_v2.json',summary)
    if summary['status_agreement']!=len(rows) or summary['portfolio_agreement']!=len(rows) or summary['author_expected_label_agreement']!=len(rows):
        raise AssertionError('semantic/portfolio/reference discrepancy!')
    return summary


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',default='results/typed_inference');p.add_argument('--repetitions',type=int,default=8);p.add_argument('--skip-scaling',action='store_true');args=p.parse_args()
    print(json.dumps(run(args.output,args.repetitions,args.skip_scaling),indent=2))
if __name__=='__main__':main()
