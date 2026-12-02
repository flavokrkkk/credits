import uuid

import pytest



def test_not_enough_credits(topup, generate, get_balance):
    topup(9)

    response = generate()

    assert response.status_code == 402
    data = get_balance()
    assert data["balance"] == 9
    assert [op["kind"] for op in data["operations"]] == ["topup"]


def test_repeated_payment_id_is_credited_once(topup, get_balance):
    payment_id = f"pay-{uuid.uuid4()}"

    first = topup(100, payment_id)
    second = topup(100, payment_id)

    assert first.status_code == second.status_code == 200
    assert second.json()["balance"] == 100
    assert len(get_balance()["operations"]) == 1


def test_failed_generation_refunds_credits(topup, generate, complete, get_balance):
    topup(10)
    generation_id = generate().json()["id"]
    assert get_balance()["balance"] == 0

    response = complete(generation_id, ok=False)

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    data = get_balance()
    assert data["balance"] == 10
    assert [op["amount"] for op in data["operations"]] == [10, -10, 10]


@pytest.mark.parametrize(("ok", "status", "balance"), [(True, "done", 0), (False, "failed", 10)])
def test_repeated_complete_changes_nothing(
    topup, generate, complete, get_balance, ok, status, balance
):
    topup(10)
    generation_id = generate().json()["id"]
    complete(generation_id, ok)
    before = get_balance()

    response = complete(generation_id, ok)

    assert response.status_code == 200
    assert response.json()["status"] == status
    assert get_balance() == before
    assert before["balance"] == balance




def test_successful_generation(topup, generate, complete, get_balance):
    topup(25)

    created = generate()
    assert created.status_code == 201
    assert created.json()["status"] == "pending"

    done = complete(created.json()["id"], ok=True)
    assert done.json()["status"] == "done"
    assert get_balance()["balance"] == 15


@pytest.mark.parametrize("first_result", [True, False])
def test_opposite_result_is_conflict(topup, generate, complete, get_balance, first_result):
    topup(10)
    generation_id = generate().json()["id"]
    complete(generation_id, first_result)
    before = get_balance()

    response = complete(generation_id, not first_result)

    assert response.status_code == 409
    assert get_balance() == before


@pytest.mark.parametrize("generation_id", [0, 999_999_999, 10**30])
def test_unknown_generation(complete, generation_id):
    assert complete(generation_id, ok=True).status_code == 404


@pytest.mark.parametrize("amount", [0, -5, 1.5, "10", True, 10**30])
def test_invalid_amount(topup, get_balance, amount):
    assert topup(amount).status_code == 422
    assert get_balance()["operations"] == []


def test_payment_id_reused_with_other_amount(topup, get_balance):
    payment_id = f"pay-{uuid.uuid4()}"
    topup(100, payment_id)

    response = topup(500, payment_id)

    assert response.status_code == 409
    assert get_balance()["balance"] == 100


def test_unknown_user_has_empty_balance(get_balance, generate):
    assert generate().status_code == 402
    data = get_balance()
    assert data["balance"] == 0
    assert data["operations"] == []
