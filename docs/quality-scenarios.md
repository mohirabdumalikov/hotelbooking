# Quality Scenarios

## Stakeholders
| Role | Interest in the System |
|------|------------------------|
| Guest | Wants a fast, reliable booking experience without double-booking errors. |
| Receptionist | Needs a unified view of bookings (web + walk-in) to avoid clashes. |
| Hotel Manager | Cares about system uptime, accurate financial deposits, and reporting. |
| Developer | Needs the code to be modular, testable, and easy to extend (e.g., adding SMS). |

## Scenarios (S1–S6)

**S1: Performance (Search)**  
- **Stimulus:** Guest searches for free rooms for a specific date range.  
- **Response:** System returns the list of available rooms.  
- **Measure:** Response time is **< 200ms** for 95% of requests.

**S2: Availability**  
- **Stimulus:** System experiences a minor server restart.  
- **Response:** System recovers and accepts bookings.  
- **Measure:** **99.9%** uptime during business hours (max 43 mins downtime/month).

**S3: Modifiability (New Notification)**  
- **Stimulus:** Hotel manager requests SMS confirmations in addition to email.  
- **Response:** Developer adds an `SmsSender` class.  
- **Measure:** Implemented in **< 2 hours** with **0 changes** to `BookingService` logic.

**S4: Security / Integrity (Race Condition)**  
- **Stimulus:** Two users attempt to book the same room for overlapping dates at the exact same millisecond.  
- **Response:** System accepts one, rejects the other as "Unavailable".  
- **Measure:** **0** double bookings occur in concurrent stress tests.

**S5: Testability**  
- **Stimulus:** Developer runs the test suite before committing code.  
- **Response:** All unit tests execute using fake dependencies.  
- **Measure:** Full suite completes in **< 5 seconds** with **8/8** tests passing.

**S6: Scalability**  
- **Stimulus:** Hotel website experiences a surge of 100 concurrent booking requests.  
- **Response:** System processes all requests without data corruption.  
- **Measure:** **100%** data integrity maintained under load.