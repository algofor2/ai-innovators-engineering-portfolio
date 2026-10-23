# Resource-advisory research note

This post-internship source review concerns monitoring and decision pipelines, not LLM serving optimization.

psutil's sampling API makes measurement interval a methodological choice; CPU percentages need defined sampling semantics. SQLite WAL allows readers alongside a writer, but it does not establish unconstrained write concurrency. Flask explicitly separates development serving from production deployment. These constraints suggest testing collection overhead, storage contention and service deployment independently.

No original paper or deployment result was supplied. Forecast accuracy, decision utility, provider latency and autoscaling effectiveness require separate datasets and evaluation criteria. A valid forecasting study would preserve temporal train/test separation and compare a stated baseline; this archive does not claim to have performed one.

References: [psutil](https://psutil.readthedocs.io/stable/index.html), [SQLite WAL](https://www.sqlite.org/wal.html), [Flask deployment](https://flask.palletsprojects.com/en/stable/deploying/). Accessed 21 October 2026. These official sources explain technology behavior, not internship participation.
