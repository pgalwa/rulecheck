def spend(balance, amount):
    if 0 <= amount <= balance:
        return balance - amount
    return None


def can_edit(owner, actor, admin, locked):
    return not locked and (actor == owner or admin)
