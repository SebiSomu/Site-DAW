import pytest

from app.seed import DEMO_CLIENT_EMAIL, DEMO_CLIENT_PASSWORD

NUT_BUTTERS = {"name": "Nut Butters", "description": "Roasted nuts, stone-ground slowly into a thick spread."}

CATEGORY_ROUTES = [
    ("get", "/api/admin/categories"),
    ("post", "/api/admin/categories"),
    ("put", "/api/admin/categories/1"),
    ("delete", "/api/admin/categories/1"),
]


@pytest.fixture()
def admin_api(api):
    assert api.post("/api/auth/login", {"email": "admin@example.com", "password": "Test-Password-123"}).status_code == 200
    return api


@pytest.fixture()
def client_api(new_api):
    client = new_api()
    assert client.post("/api/auth/login", {"email": DEMO_CLIENT_EMAIL, "password": DEMO_CLIENT_PASSWORD}).status_code == 200
    return client


@pytest.fixture()
def created(admin_api):
    response = admin_api.post("/api/admin/categories", NUT_BUTTERS)
    assert response.status_code == 201
    return response.get_json()["category"]


def call(api, method, url):
    return getattr(api, method)(url) if method in ("get", "delete") else getattr(api, method)(url, NUT_BUTTERS)


@pytest.mark.parametrize(("method", "url"), CATEGORY_ROUTES)
def test_guest_is_asked_to_log_in(api, method, url):
    assert call(api, method, url).status_code == 401


@pytest.mark.parametrize(("method", "url"), CATEGORY_ROUTES)
def test_client_cannot_manage_shelves(client_api, method, url):
    assert call(client_api, method, url).status_code == 403


def test_admin_lists_shelves_with_jar_counts(admin_api):
    categories = admin_api.get("/api/admin/categories").get_json()["categories"]
    assert {category["slug"] for category in categories} >= {"jams", "preserves", "fruit-butters", "seasonal-editions"}
    assert all(category["product_count"] > 0 for category in categories)


def test_new_shelf_gets_a_slug_and_appears_in_the_shop(admin_api, created, activity_log):
    assert created["slug"] == "nut-butters"
    assert created["product_count"] == 0
    public = admin_api.get("/api/categories").get_json()["categories"]
    assert "nut-butters" in {category["slug"] for category in public}
    assert f"category_created | category={created['id']} slug=nut-butters" in activity_log()


def test_new_jar_can_go_on_the_new_shelf(admin_api, created):
    jar = {
        "name": "Pistachio & Cacao Butter",
        "category_slug": created["slug"],
        "description": "Roasted pistachios and raw cacao.",
        "price_cents": 3900,
        "weight_grams": 250,
        "stock": 10,
    }
    response = admin_api.post("/api/admin/products", jar)
    assert response.status_code == 201
    assert response.get_json()["product"]["category"]["slug"] == "nut-butters"


def test_shelf_text_is_stored_as_plain_text(admin_api):
    response = admin_api.post(
        "/api/admin/categories", {"name": "<b>Honey</b>", "description": "<script>alert(1)</script>Raw honey"}
    )
    assert response.status_code == 201
    category = response.get_json()["category"]
    assert category["name"] == "Honey"
    assert "<" not in category["description"]


def test_duplicate_shelf_name_is_rejected(admin_api, created):
    response = admin_api.post("/api/admin/categories", {"name": "nut butters"})
    assert response.status_code == 409


def test_duplicate_slug_is_rejected(admin_api):
    response = admin_api.post("/api/admin/categories", {"name": "Jam Specials", "slug": "jams"})
    assert response.status_code == 409


def test_invalid_slug_is_rejected(admin_api):
    response = admin_api.post("/api/admin/categories", {"name": "Odd", "slug": "Not A Slug!"})
    assert response.status_code == 400


def test_rename_keeps_the_web_address(admin_api, created):
    response = admin_api.put(
        f"/api/admin/categories/{created['id']}", {"name": "Nut & Seed Butters", "slug": "something-else"}
    )
    assert response.status_code == 200
    category = response.get_json()["category"]
    assert category["name"] == "Nut & Seed Butters"
    assert category["slug"] == "nut-butters"


def test_empty_shelf_can_be_deleted(admin_api, created, activity_log):
    assert admin_api.delete(f"/api/admin/categories/{created['id']}").status_code == 204
    slugs = {category["slug"] for category in admin_api.get("/api/categories").get_json()["categories"]}
    assert "nut-butters" not in slugs
    assert f"category_deleted | category={created['id']} slug=nut-butters" in activity_log()


def test_shelf_with_jars_cannot_be_deleted(admin_api):
    jams = next(c for c in admin_api.get("/api/admin/categories").get_json()["categories"] if c["slug"] == "jams")
    response = admin_api.delete(f"/api/admin/categories/{jams['id']}")
    assert response.status_code == 409
    assert "Move them to another shelf" in response.get_json()["error"]


def test_missing_shelf_is_not_found(admin_api):
    assert admin_api.put("/api/admin/categories/9999", NUT_BUTTERS).status_code == 404
    assert admin_api.delete("/api/admin/categories/9999").status_code == 404
