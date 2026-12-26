# Brightside Physio: online booking estimate

Days are one engineer's working days. Each item has a low, likely and high. The totals come from `scope-estimate.py check`: P80 means 8 in 10 projects like this finish within that many days, if the assumptions hold.

## Work items

| ID | Item | Covers | Assumption | Low | Likely | High |
|---|---|---|---|---|---|---|
| E-01 | Availability engine and slot search | S-01, S-07 | Slots come from therapist hours minus bookings and breaks; one time zone | 4 | 6 | 9 |
| E-02 | Book, move and cancel flow | S-02 | Email sign-in by one-time link, no passwords | 3 | 5 | 7 |
| E-03 | Intake form | S-03 | One fixed form, edited in the admin, no logic between questions | 2 | 3 | 5 |
| E-04 | Email and text notifications | S-04 | Brightside already pays for an SMS provider we can call | 2 | 3 | 4 |
| E-05 | Waitlist | S-05 | First come, first served; the text holds the slot for 30 minutes | 2 | 3 | 5 |
| E-06 | Front desk console | S-06 | Desktop browser only | 4 | 6 | 8 |
| E-07 | Therapist day view | S-08 | Web page sized for a tablet, no app | 2 | 3 | 4 |
| E-08 | Deposits and refunds | S-09, S-10 | Stripe Checkout; refunds go back to the same card | 3 | 4 | 6 |
| E-09 | ClinicDesk import | S-11 | ClinicDesk's API can read appointments; one way, every 5 minutes | 3 | 4 | 7 |
| E-10 | Theme and Urdu | S-12 | Brightside supplies the Urdu copy; right-to-left layout | 2 | 4 | 6 |
| E-11 | Monthly report | S-13 | A CSV per clinic, emailed on the 1st; no dashboard | 1 | 2 | 3 |
| E-12 | Setup, QA and launch | shared | Staging, a test plan the front desk runs, one launch weekend | 4 | 6 | 9 |

## Out of scope

- A native mobile app
- S-11, the second direction: writing bookings back into ClinicDesk waits on the question below

## Questions for the client

- S-11: does ClinicDesk's API let us create appointments, or only read them? Two-way sync adds 4 to 10 days if it does.
- S-10: is a 24-hour cancellation full refund your rule for every treatment, including first visits?
- S-04: which SMS provider do you use today, and can we have API access?
- S-12: who writes and checks the Urdu copy, and by when?

## Totals

P50 50.2 days, P80 51.9, P90 52.8. That's about 10 working weeks for one engineer. If every item hits its high at once it's 73 days, which is why the four questions above come first.
