"""Deterministic CS01 corpus. Domain and template families are split together."""
LABELS=("StateRestriction","TemporalRelation")
DOMAINS=[
("discovery","campaign","campaign","active","accept registrations","registration"),
("discovery","payment","request","approved","release payment","payment"),
("discovery","inventory","batch","verified","dispatch goods","dispatch"),
("discovery","access","account","enabled","grant access","access"),
("development","booking","reservation","confirmed","assign a room","assignment"),
("development","insurance","claim","accepted","issue reimbursement","reimbursement"),
("heldout","manufacturing","work order","released","start production","production"),
("heldout","clinical","referral","authorized","schedule consultation","consultation"),
]
# Separate syntax families across splits; no template shared across splits.
TEMPLATES={
"discovery":[
("Only {state} {entity}s may {action}.","The {event} date must be after the {entity} creation date."),
("The system may {action} only while the {entity} is {state}.","The {event} timestamp must precede the {entity} expiry timestamp."),
("If the {entity} is not {state}, the system cannot {action}.","If both dates are supplied, the {event} date must be later than the {entity} creation date."),
("To {action}, the {entity} must be {state}.","The {event} deadline must be earlier than the {entity} closure date."),
],
"development":[
("Being {state} is necessary for a {entity} to permit {event}.","The date of {event} cannot be earlier than the date the {entity} was created."),
("An operation to {action} is forbidden for any {entity} whose status differs from {state}.","An operation to {action} is forbidden before the {entity} creation time."),
("Eligibility for {event} depends on whether the {entity} has status {state}.","Eligibility for {event} depends on whether the current date precedes the {entity} deadline."),
("The prerequisite for {event} is the {state} status of the {entity}.","The prerequisite for {event} is a timestamp later than the {entity} creation timestamp."),
],
"heldout":[
("Regardless of the calendar date, a {entity} permits {event} only in status {state}.","Regardless of status, {event} must occur before the {entity} expiry date."),
("The condition governing {event} is that the {entity} be {state}.","The condition governing {event} is that its time be later than the {entity} creation time."),
("Check the {entity} status: unless it is {state}, do not {action}.","Check the {entity} deadline: unless the current time is earlier, do not {action}."),
("No {event} is allowed for a {entity} in any status other than {state}.","No {event} is allowed at or after the {entity} deadline."),
]}
def cases(split=None):
    rows=[]
    for group,domain,entity,state,action,event in DOMAINS:
        if split and group!=split:continue
        for pair,templates in enumerate(TEMPLATES[group]):
            for label,template in zip(LABELS,templates):
                sentence=template.format(entity=entity,state=state,action=action,event=event)
                for order in range(2):
                    labels=LABELS if order==0 else LABELS[::-1]
                    rows.append(dict(id=f"{domain}-{pair}-{label}-{order}",split=group,domain=domain,
                       pair=pair,label=label,order=order,sentence=sentence,
                       prompt=f"Classify this restriction as {labels[0]} or {labels[1]}. Reply with exactly one label.\n\n{sentence}"))
    return rows
