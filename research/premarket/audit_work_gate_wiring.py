"""Read-only check of whether the pinned WORK route supplies required inputs."""
import argparse
import ast
import json
from pathlib import Path
import re


def check(archive, sessions, workflow):
    def fn(text,name):
        return next(x for x in ast.parse(text).body if isinstance(x,ast.FunctionDef) and x.name==name)
    price_archive=fn(archive.read_text(), 'validate_payloads')
    proof_literals={kw.arg:kw.value.value for kw in ast.walk(price_archive)
        if isinstance(kw,ast.keyword) and kw.arg in ('regular_session_price_certified',
         'corporate_actions_certified') and isinstance(kw.value,ast.Constant)}
    consumer=sessions.read_text()
    assert "validate_payloads(data,days)==src['verification']" in consumer
    assert "attested==scope and duplicate_scope_verified" in consumer
    config=workflow.read_text()
    commands=[l.strip() for l in config.splitlines() if re.search(r'python\s+.*work_krx_sessions\.py',l)]
    assert commands
    required=('--listing','--risk','--market-pins','--sector')
    proof_args=[{arg:bool(re.search(r'(?<!\w)'+re.escape(arg)+r'(?:\s|=|$)',cmd)) for arg in required}
                for cmd in commands]
    return dict(raw_validator_literals=proof_literals,
                official_input_arguments_by_command=proof_args,
                exporter_has_core_pass="core_pass=r.get('core_pass') is True" in consumer,
                exporter_has_duplicate="duplicate_clear_20d=r.get('duplicate_clear_20d') is True" in consumer,
                exporter_has_market_evidence="evidence=r.get('market_evidence',{})" in consumer,
                source_override_permitted=False, no_send=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','sessions','workflow'):
        p.add_argument(name,type=Path)
    print(json.dumps(check(**vars(p.parse_args())),indent=2))
