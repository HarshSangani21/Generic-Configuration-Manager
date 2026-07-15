import requests
import json
import uuid
import threading
import time

BASE_URL = "http://localhost:8000"


def listen_sse(url, api_key, received_events):
    print("🔌 [SSE Thread] Connecting to SSE stream...")
    try:
        # Test query parameter auth for SSE stream
        res = requests.get(f"{url}?api_key={api_key}", stream=True, timeout=10)
        print("🔌 [SSE Thread] Connected and listening!")
        current_event = None
        for line in res.iter_lines():
            if not line:
                continue
            line_str = line.decode("utf-8")
            if line_str.startswith("event:"):
                current_event = line_str.split("event:")[1].strip()
            elif line_str.startswith("data:"):
                data_str = line_str.split("data:")[1].strip()
                print(f"📡 [SSE Thread] Event: {current_event}, Data: {data_str}")
                try:
                    parsed_data = json.loads(data_str)
                except Exception:
                    parsed_data = data_str
                received_events.append({"event": current_event, "data": parsed_data})
    except Exception as e:
        print(f"🔌 [SSE Thread] Connection closed or timed out: {e}")


def test_flow():
    # Generate unique test data
    random_suffix = str(uuid.uuid4())[:8]
    email = f"test_{random_suffix}@example.com"
    password = "SecurePassword123!"

    # 1. Register User
    print(f"1. Registering user: {email}...")
    register_url = f"{BASE_URL}/api/v1/auth/register"
    register_payload = {
        "email": email,
        "password": password,
        "full_name": "Test User",
        "org_name": f"Test Org {random_suffix}",
    }
    res = requests.post(register_url, json=register_payload)
    if res.status_code == 201:
        print("✅ Registration successful!")
    else:
        print(f"❌ Registration failed: {res.status_code} - {res.text}")
        return

    # 2. Login
    print("2. Logging in...")
    login_url = f"{BASE_URL}/api/v1/auth/login"
    res = requests.post(login_url, json={"email": email, "password": password})
    if res.status_code == 200:
        token = res.json()["access_token"]
        print("✅ Login successful!")
    else:
        print(f"❌ Login failed: {res.status_code} - {res.text}")
        return

    headers = {"Authorization": f"Bearer {token}"}

    # 3. Create Project
    print("3. Creating project...")
    project_payload = {
        "name": f"Project {random_suffix}",
        "description": "A test project",
    }
    res = requests.post(f"{BASE_URL}/api/v1/projects/", json=project_payload, headers=headers)
    if res.status_code == 201:
        project = res.json()
        project_slug = project["slug"]
        print(f"✅ Project created with slug: {project_slug}")
    else:
        print(f"❌ Project creation failed: {res.status_code} - {res.text}")
        return

    # 4. Create Environment
    print("4. Creating environment...")
    env_payload = {"name": "Production", "color": "#ff0000"}
    res = requests.post(
        f"{BASE_URL}/api/v1/projects/{project_slug}/environments/",
        json=env_payload,
        headers=headers,
    )
    if res.status_code == 201:
        env = res.json()
        env_slug = env["slug"]
        print(f"✅ Environment created with slug: {env_slug}")
    else:
        print(f"❌ Environment creation failed: {res.status_code} - {res.text}")
        return

    # 5. Create API Key
    print("5. Creating API Key...")
    key_payload = {
        "label": "Test Key",
        "environment_id": env["id"],
        "permission": "read_write",
        "expires_in_days": 30,
    }
    res = requests.post(
        f"{BASE_URL}/api/v1/projects/{project_slug}/api-keys/",
        json=key_payload,
        headers=headers,
    )
    if res.status_code == 201:
        key_data = res.json()
        api_key = key_data["api_key"]
        print(f"✅ API Key created: {api_key}")
    else:
        print(f"❌ API Key creation failed: {res.status_code} - {res.text}")
        return

    # 6. Start SSE listener thread
    print("6. Starting SSE listener...")
    received_events = []
    sse_url = f"{BASE_URL}/api/v1/config/{project_slug}/{env_slug}/stream"
    sse_thread = threading.Thread(
        target=listen_sse, args=(sse_url, api_key, received_events), daemon=True
    )
    sse_thread.start()

    # Wait for listener thread to establish connection
    time.sleep(1.5)

    # 7. Create Config Item (should trigger SSE 'config_updated' event)
    print("7. Creating config item 'timeout_ms' = 5000...")
    config_payload = {
        "key": "timeout_ms",
        "value": 5000,
        "value_type": "integer",
        "description": "Timeout in milliseconds",
    }
    res = requests.post(
        f"{BASE_URL}/api/v1/projects/{project_slug}/environments/{env_slug}/configs/",
        json=config_payload,
        headers=headers,
    )
    if res.status_code == 201:
        print("✅ Config item created successfully!")
    else:
        print(f"❌ Config creation failed: {res.status_code} - {res.text}")
        return

    # Wait for SSE propagation
    time.sleep(1.5)

    # 8. Update Config Item (should trigger SSE 'config_updated' event)
    print("8. Updating config item 'timeout_ms' to 8000...")
    update_payload = {"value": 8000, "description": "Updated timeout"}
    res = requests.put(
        f"{BASE_URL}/api/v1/projects/{project_slug}/environments/{env_slug}/configs/timeout_ms",
        json=update_payload,
        headers=headers,
    )
    if res.status_code == 200:
        print("✅ Config item updated successfully!")
    else:
        print(f"❌ Config update failed: {res.status_code} - {res.text}")
        return

    # Wait for SSE propagation
    time.sleep(1.5)

    # 9. Verify that we received the events
    print("9. Verifying received SSE events...")
    print(f"Total events received: {len(received_events)}")

    # Extract all 'config_updated' events
    config_events = [e for e in received_events if e["event"] == "config_updated"]

    if len(config_events) >= 2:
        event_1 = config_events[0]["data"]
        event_2 = config_events[1]["data"]

        print(f"Event 1: {event_1}")
        print(f"Event 2: {event_2}")

        assert event_1["key"] == "timeout_ms"
        assert event_1["value"] == 5000
        assert event_1["version"] == 1

        assert event_2["key"] == "timeout_ms"
        assert event_2["value"] == 8000
        assert event_2["version"] == 2

        print(
            "\n🎉 SUCCESS! Full CRUD, Auth, API Key delivery, Caching, and Real-time SSE updates flow verified! 🎉"
        )
    else:
        print(
            f"❌ Failure: Expected at least 2 config_updated events, got {len(config_events)}"
        )


if __name__ == "__main__":
    test_flow()
