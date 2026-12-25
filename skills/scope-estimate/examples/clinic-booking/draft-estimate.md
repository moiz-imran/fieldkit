# Brightside Physio: online booking estimate (first draft)

Days are one engineer's working days. Ranges are low, likely and high.

## Work items

| ID | Item | Covers | Assumption | Low | Likely | High |
|---|---|---|---|---|---|---|
| E-01 | Availability engine and slot search | S-01, S-07 | Slots come from therapist hours minus bookings and breaks; one time zone | 4 | 6 | 9 |
| E-02 | Book, move and cancel flow | S-02 | Email sign-in by one-time link, no passwords | 3 | 5 | 7 |
| E-03 | Intake form | S-03 | One fixed form, edited in the admin, no logic between questions | 2 | 3 | 5 |
| E-04 | Email and text notifications | S-04 | Brightside already has an SMS account we can use | 2 | 3 | 4 |
| E-05 | Front desk console | S-06 | Desktop browser only | 4 | 6 | 8 |
| E-06 | Therapist day view | S-08 | Web page sized for a tablet, no app | 2 | 3 | 4 |
| E-07 | Deposits | S-09 | Card payments through Stripe Checkout | 2 | 3 | 5 |
| E-08 | ClinicDesk sync | S-11 | ClinicDesk has an API we can use | 1 | 6 | 12 |
| E-09 | Theme and Urdu translation | S-12 | Brightside supplies the Urdu copy; right-to-left layout | 2 | 4 | 6 |

## Out of scope

- A native mobile app

## Questions for the client

- Who answers patient questions about a booking once it's online?

## Totals

P50 39 days, P80 44, P90 47
