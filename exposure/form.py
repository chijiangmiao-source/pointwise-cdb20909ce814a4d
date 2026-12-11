INSERT = 1
REMOVE = 2


def check_duration(value):
    if type(value) is not int or not 1 <= value <= 65535:
        raise ValueError('invalid duration')


def validate(size, kind, position, amount):
    if type(position) is not int or not 0 <= position <= size:
        raise ValueError('invalid position')
    if kind == INSERT:
        check_duration(amount)
    elif kind == REMOVE:
        if type(amount) is not int or amount < 1 or amount > size - position:
            raise ValueError('invalid removal')
    else:
        raise ValueError('unknown edit')
