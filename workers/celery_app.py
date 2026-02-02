# Celery application definition and configuration

from celery import Celery
# from core.config import settings

# Create the main Celery application instance.
# The first argument is the name of the current module.
# The 'broker' and 'backend' arguments tell Celery to use our Redis server
# for both receiving tasks and storing task results.
celery_app = Celery(
    "trading_workers",
    broker="redis://localhost:6379/1",
    backend="redis://localhost:6379/2",
    include=[
        'workers.task_load_all_ticks',
    ]
)

# # Optional configuration
# celery_app.conf.update(
#     task_serializer='json',
#     accept_content=['json'],  # Ignore other content
#     result_serializer='json',
#     timezone='UTC',
#     enable_utc=True,
# )

if __name__ == '__main__':
    celery_app.start()
