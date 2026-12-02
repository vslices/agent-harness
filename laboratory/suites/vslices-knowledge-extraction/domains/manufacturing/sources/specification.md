A production order identifies a product and planned quantity.

Planned production quantity must be a positive integer.

A bill of materials lists component quantities per finished unit.

Every listed component quantity must be positive.

Releasing a production order reserves planned quantity multiplied by each component quantity.

Release requires sufficient available stock for every component.

A draft production order may become released.

A completed quantity cannot exceed the planned quantity.

Completing a released order consumes reserved components and adds finished stock.

Cancelling a released order before consumption releases reservations without producing finished stock.

Component reservation prevents promising the same stock to multiple orders.
