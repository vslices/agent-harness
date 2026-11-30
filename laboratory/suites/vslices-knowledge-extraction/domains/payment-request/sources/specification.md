A payment request identifies a funding account and an amount.

A payment request amount must be greater than zero.

Each funding account has a collection of payment requests.

An account's approved payment amounts must not exceed its allocated funds in aggregate.

Only an assigned reviewer may approve a payment request.

A payment request may be approved only after submission.

Approving a payment request reserves its amount against available account funds.

A submitted payment request may be rejected with a nonempty reason.

Cancelling an approved, unpaid request releases its reservation.

A paid request cannot be cancelled; a separate reversal is required.

Reservations prevent committing the same funds twice.
