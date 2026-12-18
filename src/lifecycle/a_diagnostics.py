"""A semantic-category report with dependent metamorphic tests split out."""
from collections import defaultdict,Counter
from pathlib import Path
import csv,json
from experiments.common import ROOT,write_csv,write_json


def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    with (ROOT/'results/A/a_cases.csv').open(newline='') as f:rows=list(csv.DictReader(f))
    assert len(rows)==216
    by=defaultdict(list)
    for r in rows:by[(r['group'],r['family'])].append(r)
    tbl=[]
    for (group,family),v in sorted(by.items()):
        tbl.append({'source_group':group,'rule_or_mutation_family':family,'n_dependent_cases':len(v),
            'supported':sum(z['independent_oracle']=='model_relative_supported' for z in v),
            'open':sum(z['independent_oracle']=='open' for z in v),
            'refuted':sum(z['independent_oracle']=='model_refuted' for z in v),
            'verdict_correct':sum(z['verdict_correct']=='True' for z in v),
            'exact_blockers':sum(z['blockers_exact']=='True' for z in v),
            'open_alternatives_exact':sum(z['alternative_branches_exact']=='True' for z in v)})
    write_csv(out/'a_by_rule_family.csv',tbl)
    t=list(csv.DictReader((ROOT/'results/A/typed_multiaxis/scaling_multiaxis.csv').open()))
    write_json(out/'a_review_summary.json',{
        'case_counts_by_dependence':dict(Counter(z['group'] for z in rows)),
        'reference_verdicts':dict(Counter(z['independent_oracle'] for z in rows)),
        'agreement_claim_verdict':sum(z['verdict_correct']=='True' for z in rows),
        'agreement_indexed_blockers':sum(z['blockers_exact']=='True' for z in rows),
        'category_rows':len(tbl),
        'scaling_configurations':len(t),
        'scaling_right_censored':sum(z['status']!='completed' for z in t),
        'scaling_dimensions':['n_actions','n_scope_atoms','n_rules','graph_depth','shared_proof_tasks'],
        'scaling_budget_field':'right_censored_at_s',
        'source_derived_chain_report':'results/A/external_chain_timeline.json',
        'blocker_semantics':'All missing required leaf facts for selected derivation, not a guaranteed cardinality-minimal hitting-set diagnosis.',
        'metamorphic_renamings_not_independent_projects':True})
    return tbl

if __name__ == '__main__':
    import sys
    run(sys.argv[1] if len(sys.argv)>1 else 'results/A')
