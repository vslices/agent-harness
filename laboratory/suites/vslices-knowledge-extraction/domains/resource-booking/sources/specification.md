A booking identifies a resource and a time interval.

A booking end time must be strictly later than its start time.

Booking intervals include their start and exclude their end.

Confirmed bookings for the same resource must not overlap.

Bookings for different resources may overlap.

A resource must be enabled before a booking can be confirmed.

A pending booking can become confirmed or cancelled.

Cancelling a confirmed booking frees its interval.

Only the booking owner or a scheduler may cancel a booking.

A booking may be extended only if its new interval does not conflict with another confirmed booking for that resource.

Conflict prevention avoids double allocation of resources.
