# Only the isolated research subprocess adds this directory to PYTHONPATH.
import os
if os.environ.get('C3_RESEARCH_RAW_CACHE'):
    import c3_source_archive as source
    from monthly_cache import CachedKRX
    original=source.collect_source
    def research_collect(asof,root,env=None,client=None,live=None):
        from pathlib import Path
        env=dict(os.environ if env is None else env)
        env.pop('GH_TOKEN',None)
        diagnostics=dict(asof=asof,requests=[])
        provider=CachedKRX(env.get('KRX_AUTH_KEY',''),Path(root)/'krx_live_attempt',diagnostics,env['C3_RESEARCH_RAW_CACHE'])
        try:
            payloads,provenance=original(asof,root,env=env,live=provider)
            provenance['research_cache_used']=True
            return payloads,provenance
        finally:
            source.write(Path(root)/'research_cache_diagnostics.json',diagnostics)
    source.collect_source=research_collect
