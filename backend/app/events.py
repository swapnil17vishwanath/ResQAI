import asyncio
import json
import logging
from uuid import uuid4

from redis import Redis
from redis.asyncio import Redis as AsyncRedis
from redis.exceptions import RedisError

from .config import REDIS_URL

logger = logging.getLogger(__name__)
CHANNEL = "resqai.events"
publisher = Redis.from_url(REDIS_URL, socket_timeout=2) if REDIS_URL else None
subscribers: set[asyncio.Queue] = set()
INSTANCE = str(uuid4())
loop = None


def broadcast(event: dict):
    for queue in tuple(subscribers):
        if queue.full():
            queue.get_nowait()
        queue.put_nowait(event)


def publish(*event_types: str):
    for event_type in event_types:
        event = {"type": event_type, "instance": INSTANCE}
        if loop:
            loop.call_soon_threadsafe(broadcast, event)
        if publisher:
            try:
                publisher.publish(CHANNEL, json.dumps(event))
            except RedisError:
                logger.warning("Redis publish failed; local delivery is still active.")


async def consume():
    if not REDIS_URL:
        return
    async with AsyncRedis.from_url(REDIS_URL) as client:
        while True:
            try:
                async with client.pubsub() as subscription:
                    await subscription.subscribe(CHANNEL)
                    async for message in subscription.listen():
                        if message["type"] == "message":
                            event = json.loads(message["data"])
                            if event["instance"] != INSTANCE:
                                broadcast(event)
            except (RedisError, ValueError, KeyError, TypeError):
                logger.warning("Redis event subscription interrupted.")
                await asyncio.sleep(2)
