When we book something, we note which resource and the time interval.

A booking must finish after it begins; zero-length bookings are not allowed.

We count the start as occupied time but not the exact end instant.

We never allow two confirmed reservations to overlap for the same resource.

It's fine if reservations for different resources happen at the same time.

We can only confirm a reservation for a resource that's enabled.

A pending booking can go either to confirmed or to cancelled.

If a confirmed reservation is cancelled, its time becomes free again.

A booking can be cancelled by its owner or by a scheduler, and nobody else.

We only extend a booking if the new interval won't overlap another confirmed booking for that resource.

We check overlaps to make sure we don't promise the same resource twice.
