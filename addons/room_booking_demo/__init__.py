from . import models


def post_init_hook(env):
    env['room.booking.demo'].load()