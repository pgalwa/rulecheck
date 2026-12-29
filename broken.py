def spend(balance, amount):
    return None if amount > balance else balance - amount


def can_edit(owner, actor, admin, locked):
    return admin or (not locked and actor == owner)
