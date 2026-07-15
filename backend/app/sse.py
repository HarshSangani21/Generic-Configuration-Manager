"""
SSE Event Broker using Redis Pub/Sub.
"""

import asyncio
import json
from typing import Any
from app.cache import get_redis


async def publish_config_change(
    project_slug: str, env_slug: str, key: str, value: Any, version: int
) -> None:
    """Publish a configuration update event to the Redis Pub/Sub channel."""
    try:
        client = get_redis()
        channel = f"config_events:{project_slug}:{env_slug}"
        payload = {"key": key, "value": value, "version": version}
        await client.publish(channel, json.dumps(payload))
        print(f"📡 Published change event for {project_slug}/{env_slug} [{key}]")
    except Exception as e:
        print(f"⚠️ Redis publish error: {e}")


async def config_event_generator(project_slug: str, env_slug: str):
    """
    FastAPI StreamingResponse generator that subscribes to Redis Pub/Sub
    for config updates and streams them to the client.
    """
    try:
        client = get_redis()
        pubsub = client.pubsub()
        channel = f"config_events:{project_slug}:{env_slug}"

        await pubsub.subscribe(channel)
        print(f"🔌 SSE client subscribed to channel: {channel}")

        # Send an initial ping to establish connection
        yield "event: ping\ndata: {}\n\n"

        while True:
            try:
                # Retrieve message with 1s timeout to check for disconnects
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message and message.get("data"):
                    data = message["data"]
                    yield f"event: config_updated\ndata: {data}\n\n"
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"⚠️ SSE read error: {e}")
                # Send error event or ping to keep alive
                yield "event: error\ndata: Connection error\n\n"
                await asyncio.sleep(2.0)

            # Keep-alive ping every few seconds if no updates
            await asyncio.sleep(0.5)

    finally:
        # Cleanup
        print(f"🔌 SSE client unsubscribing from channel: {channel}")
        try:
            await pubsub.unsubscribe(channel)
            await pubsub.close()
        except Exception:
            pass
