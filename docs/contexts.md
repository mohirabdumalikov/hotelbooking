# Contexts and Ubiquitous Language

## Words (18 terms)
1. **Room** (Code: `Room`): A physical space in the hotel.
2. **RoomId** (Code: `room_id`): Unique identifier for a room (e.g., "R7").
3. **RoomType** (Code: `room_type`): Category of room (e.g., "standard", "deluxe").
4. **Stay** (Code: N/A): The period a guest occupies a room.
5. **StartDate** (Code: `start_date`): First night of the stay.
6. **EndDate** (Code: `end_date`): Last night of the stay.
7. **Deposit** (Code: N/A yet): Partial upfront payment required to secure a booking.
8. **Confirmed** (Code: `status="Confirmed"`): Booking is active and valid.
9. **Paid** (Code: N/A yet): Financial transaction completed successfully.
10. **Sent** (Code: `send_called=True`): Notification successfully dispatched.
11. **Booking** (Code: `Booking`): The agreement between guest and hotel.
12. **BookingId** (Code: `booking_id`): Unique identifier for a booking (e.g., "R100").
13. **GuestName** (Code: `guest_name`): Name of the person making the reservation.
14. **Cancel** (Code: `cancel_booking`): Action to void a booking.
15. **Cancelled** (Code: `status="Cancelled"`): Booking is no longer active.
16. **Unavailable** (Code: Return string `"Unavailable"`): Room cannot be booked for dates.
17. **Email** (Code: `EmailSender`): Primary notification channel.
18. **SMS** (Code: `SmsSender`): Secondary notification channel (future).

---

## The Four Contexts

### 1. Rooms Context
- **Job:** Manage physical room inventory and maintenance status.
- **Words:** Room, RoomId, RoomType.
- **Rules this context owns:** A room can be marked "out of service" for repairs.
- **Needs from others:** Nothing.
- **Tells others:** Reservations (when a room becomes unavailable).

### 2. Reservations Context (Core)
- **Job:** Handle the lifecycle and business rules of a guest's stay booking.
- **Words:** Booking, BookingId, GuestName, Stay, StartDate, EndDate, Confirmed, Cancelled, Unavailable.
- **Rules this context owns:** One room, one night, at most one guest (no overlaps).
- **Needs from others:** Rooms (to check availability), Payments (to verify deposit).
- **Tells others:** Notifications (to announce a booking or cancellation).

### 3. Payments Context
- **Job:** Process financial transactions and track payment status.
- **Words:** Deposit, Paid.
- **Rules this context owns:** A 30% deposit is required to transition a booking to "Confirmed".
- **Needs from others:** Reservations (booking details and amount).
- **Tells others:** Reservations (payment success/failure status).

### 4. Notifications Context
- **Job:** Deliver messages to guests and staff via various channels.
- **Words:** Email, SMS, Sent.
- **Rules this context owns:** Must attempt delivery at least once on booking confirmation.
- **Needs from others:** Reservations (guest name and message content).
- **Tells others:** Nothing (it is a sink).

## Same Word, Different Meaning

- **Room**: In the *Rooms* context, it is a physical asset with maintenance states (e.g., "needs cleaning"). In the *Reservations* context, it is merely a `room_id` string used to link a stay to an inventory item.
- **Status**: In *Reservations*, "Status" means `Confirmed` or `Cancelled`. In *Payments*, "Status" means `Paid` or `Unpaid`. They are not the same: a booking can be `Confirmed` but `Unpaid` (if payment is delayed), or `Paid` but `Cancelled` (awaiting refund).
- **Cancel**: In *Reservations*, it means freeing up the dates for future guests. In *Payments*, it means triggering a refund workflow. 
- **Shared Status Rule**: There is no single "shared status" across the system. Each context maintains its own status relevant to its job, and they are synchronized via events, not shared database columns.

## Rule Owners

1. **"Search free rooms"** → **Reservations**. *Reason:* It orchestrates the query, even though it asks the Rooms context for raw availability data.
2. **"Book a room"** → **Reservations**. *Reason:* This is the core aggregate root and lifecycle manager of a booking.
3. **"Refuse a clash"** → **Reservations**. *Reason:* Enforcing the "no overlap" invariant is the primary job of the reservation logic.
4. **"Cancel a booking"** → **Reservations**. *Reason:* Changing the booking lifecycle state belongs to the booking manager.
5. **"View a booking"** → **Reservations**. *Reason:* Retrieval of the booking aggregate.
6. **"Send notification on booking"** → **Notifications**. *Reason:* The *act* of sending and retrying delivery is owned by Notifications, even though Reservations triggers it.
7. **"Take a 30% deposit"** → **Payments**. *Reason:* Financial rules, calculations, and transaction tracking belong strictly to Payments.
8. **"Room out of service for repairs"** → **Rooms**. *Reason:* Physical inventory state management is the sole responsibility of the Rooms context.


## Between Contexts (Borders)

**Border 1: Reservations → Rooms**
- **Type:** Query
- **Fields:** `room_id` (string), `start_date` (date), `end_date` (date)
- **Returns:** `is_available` (boolean)

**Border 2: Reservations → Payments**
- **Type:** Command
- **Fields:** `booking_id` (string), `amount` (decimal)
- **Returns:** `payment_status` (enum: Paid, Failed)

**Border 3: Reservations → Notifications**
- **Type:** Event (Fire-and-forget)
- **Fields:** `booking_id` (string), `guest_name` (string), `message` (string)
- **Returns:** None (asynchronous)