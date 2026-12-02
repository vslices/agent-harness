An access grant associates a subject, a role and a resource.

The same subject, role and resource combination may appear at most once among active grants.

A role contains a set of permissions.

A role may inherit permissions from other roles.

Role inheritance must be acyclic.

An explicit deny overrides an allow for the same subject, action and resource.

Only a resource administrator may grant a role on that resource.

A subject must be active when a grant is created.

Revoking a grant removes permissions derived solely from that grant.

An optional grant expiry must be strictly later than grant creation time.

Explicit denial supports exceptional restrictions without removing unrelated grants.
