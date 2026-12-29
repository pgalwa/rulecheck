def spend(balance, amount, result):
    if amount < 0 or amount > balance:
        return result is None
    return type(result) is int and result >= 0 and result + amount == balance


def can_edit(owner, actor, admin, locked, result):
    if locked:
        return result is False
    return result is (admin or owner == actor)


contracts = {
    spend: dict(balance=range(101), amount=range(-1, 102)),
    can_edit: dict(owner=range(3), actor=range(3),
                   admin=(False, True), locked=(False, True)),
}
