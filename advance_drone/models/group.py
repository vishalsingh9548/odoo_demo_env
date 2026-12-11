# -*- coding: utf-8 -*-
"""The ONE access group of this module (Settings > Users > "Advance Drone" > Administrator).

Everything this module adds - fields, views, buttons, menus, dashboards and every new or overridden method -
works only for users in this group. For everybody else standard Odoo behaves exactly as if the module were not
installed, so other demos on the same server are not touched."""
import functools

from odoo import _
from odoo.exceptions import AccessError

GROUP = 'advance_drone.group_advdrone_admin'


def in_group(env):
    """True when the current user belongs to the Advance Drone administrator group."""
    return env.user.has_group(GROUP)


def accel_only(func):
    """Decorator for every NEW method (buttons, actions) of this module: refuses users outside the group."""
    @functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        if not in_group(self.env):
            raise AccessError(_('This action belongs to the Advance Drone module (group "Advance Drone / Administrator").'))
        return func(self, *args, **kwargs)
    return wrapper
