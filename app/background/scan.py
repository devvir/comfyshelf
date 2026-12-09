"""The staging folder watched every second, and the whole library rescanned every few minutes."""
from .. import context, jobs

worker = jobs.periodic(context.settings)
