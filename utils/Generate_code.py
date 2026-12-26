import secrets


def generate_code(n=8):
    return ''.join(secrets.choice('0123456789') for _ in range(n))
