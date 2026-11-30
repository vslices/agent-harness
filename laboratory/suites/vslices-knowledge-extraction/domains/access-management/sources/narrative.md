When we grant access, we record who gets which role on which resource.

We don't allow duplicate active grants for the same subject, role and resource.

Each role is made up of a set of permissions.

A role can pick up permissions from other roles it inherits from.

We never allow roles to inherit in a cycle.

Even if someone has an allow, an explicit deny for that same person, action and resource wins.

Only an administrator of a resource can grant a role on it.

We only create access grants for subjects that are active.

When we revoke a grant, permissions that came only from that grant disappear.

If a grant expires, the expiry has to come after it was created.

We use explicit denies to impose exceptions without taking away unrelated grants.
