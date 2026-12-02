import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

THREADS = 10


def run_parallel(action):
    barrier = Barrier(THREADS)

    def worker(_):
        barrier.wait()
        return action()

    with ThreadPoolExecutor(max_workers=THREADS) as executor:
        return list(executor.map(worker, range(THREADS)))


def test_parallel_charges_do_not_overspend(topup, generate, get_balance):
    topup(30)
    for _ in range(5):
        responses = run_parallel(generate)

        codes = sorted(r.status_code for r in responses)
        assert codes == [201] * 3 + [402] * 7
        assert get_balance()["balance"] == 0

        topup(30)

    operations = get_balance()["operations"]
    assert sum(op["kind"] == "charge" for op in operations) == 15
    assert sum(op["amount"] for op in operations) == get_balance()["balance"]


def test_parallel_topups_with_same_payment_id(topup, get_balance):
    payment_id = f"pay-{uuid.uuid4()}"

    responses = run_parallel(lambda: topup(100, payment_id))

    assert [r.status_code for r in responses] == [200] * THREADS
    assert get_balance()["balance"] == 100


def test_parallel_failed_completes_refund_once(topup, generate, complete, get_balance):
    topup(10)
    generation_id = generate().json()["id"]

    responses = run_parallel(lambda: complete(generation_id, False))

    assert [r.status_code for r in responses] == [200] * THREADS
    assert get_balance()["balance"] == 10
