# Requirements

**R1: Search free rooms**  
Given a date range, the system must return a list of available rooms.  
*Example:* 12–14 November → R7, R8

**R2: Book a room**  
Given a room, guest name, and date range, the system creates a booking and returns a unique Booking ID.  
*Example:* Maya books R7 for 12–14 Nov → Accepted, ID: R101

**R3: Refuse a clash**  
If a room is already booked for overlapping dates, the system must reject the new booking.  
*Example:* Omar asks for R7 on 13–15 Nov → Unavailable

**R4: Cancel a booking**  
Given a Booking ID, the system cancels the booking and frees the room for those dates.  
*Example:* Maya cancels R101 → R7 is free again.

**R5: View a booking**  
Given a Booking ID, the system returns the booking details (Guest, Room, Dates, Status).  
*Example:* Look up R101 → Maya, R7, 12–14 November, Confirmed

**R6: Send notification on booking**  
When a room is successfully booked, the system must trigger a confirmation notification to the guest.