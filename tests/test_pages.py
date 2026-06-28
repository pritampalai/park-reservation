"""Tests for health check and UI page endpoints (tests 1, 12 from manual suite)."""


def test_health_check(client):
    """Test 1: Health endpoint returns ok."""
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_staff_dashboard_serves_html(client):
    """Test 12a: GET / serves the staff dashboard HTML page."""
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "Lightning Lane" in res.text


def test_booking_page_serves_html(client):
    """Test 12b: GET /booking serves the guest booking HTML page."""
    res = client.get("/booking")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "Lightning Lane" in res.text


def test_api_docs_reachable(client):
    """Test 12c: Swagger UI is reachable."""
    res = client.get("/docs")
    assert res.status_code == 200
