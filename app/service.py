from psycopg import Connection

GENERATION_COST = 10


class NotEnoughCredits(Exception):
    pass


class GenerationNotFound(Exception):
    pass


class Conflict(Exception):
    pass


def topup(conn: Connection, user_id: str, payment_id: str, amount: int) -> int:
    conn.execute(
        "INSERT INTO users (user_id) VALUES (%s) ON CONFLICT DO NOTHING",
        (user_id,),
    )
    inserted = conn.execute(
        """
        INSERT INTO operations (user_id, kind, amount, payment_id)
        VALUES (%s, 'topup', %s, %s)
        ON CONFLICT (payment_id) DO NOTHING
        RETURNING id
        """,
        (user_id, amount, payment_id),
    ).fetchone()

    if inserted:
        conn.execute(
            "UPDATE users SET balance = balance + %s WHERE user_id = %s",
            (amount, user_id),
        )
    else:
        previous = conn.execute(
            "SELECT user_id, amount FROM operations WHERE payment_id = %s",
            (payment_id,),
        ).fetchone()
        if (previous["user_id"], previous["amount"]) != (user_id, amount):
            raise Conflict("payment_id уже использован с другими параметрами")

    return get_user_balance(conn, user_id)


def create_generation(conn: Connection, user_id: str) -> dict:
    charged = conn.execute(
        """
        UPDATE users SET balance = balance - %(cost)s
        WHERE user_id = %(user_id)s AND balance >= %(cost)s
        RETURNING balance
        """,
        {"user_id": user_id, "cost": GENERATION_COST},
    ).fetchone()
    if not charged:
        raise NotEnoughCredits(f"недостаточно кредитов, нужно {GENERATION_COST}")

    generation = conn.execute(
        "INSERT INTO generations (user_id) VALUES (%s) RETURNING id, user_id, status",
        (user_id,),
    ).fetchone()
    conn.execute(
        """
        INSERT INTO operations (user_id, kind, amount, generation_id)
        VALUES (%s, 'charge', %s, %s)
        """,
        (user_id, -GENERATION_COST, generation["id"]),
    )
    return generation


def complete_generation(conn: Connection, generation_id: int, ok: bool) -> dict:
    generation = conn.execute(
        "SELECT id, user_id, status FROM generations WHERE id = %s FOR UPDATE",
        (generation_id,),
    ).fetchone()
    if not generation:
        raise GenerationNotFound("задача не найдена")

    new_status = "done" if ok else "failed"
    if generation["status"] == new_status:
        return generation
    if generation["status"] != "pending":
        raise Conflict(f"задача уже в статусе {generation['status']}")

    conn.execute(
        "UPDATE generations SET status = %s WHERE id = %s",
        (new_status, generation_id),
    )
    if not ok:
        refund(conn, generation_id, generation["user_id"])
    return {**generation, "status": new_status}


def refund(conn: Connection, generation_id: int, user_id: str) -> None:
    operation = conn.execute(
        """
        INSERT INTO operations (user_id, kind, amount, generation_id)
        SELECT user_id, 'refund', -amount, generation_id
        FROM operations
        WHERE generation_id = %s AND kind = 'charge'
        RETURNING amount
        """,
        (generation_id,),
    ).fetchone()
    conn.execute(
        "UPDATE users SET balance = balance + %s WHERE user_id = %s",
        (operation["amount"], user_id),
    )


def get_user_balance(conn: Connection, user_id: str) -> int:
    user = conn.execute(
        "SELECT balance FROM users WHERE user_id = %s", (user_id,)
    ).fetchone()
    return user["balance"] if user else 0


def get_operations(conn: Connection, user_id: str) -> list[dict]:
    return conn.execute(
        """
        SELECT id, kind, amount, payment_id, generation_id, created_at
        FROM operations
        WHERE user_id = %s
        ORDER BY id
        """,
        (user_id,),
    ).fetchall()
