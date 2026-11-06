# Three-member participation and viva guide

## Identity fields to complete
College: ____________________
Course / semester: ____________________
Faculty guide: ____________________
Member 1 name / roll: ____________________
Member 2 name / roll: ____________________
Member 3 name / roll: ____________________

## Proposed allocation (not a claim of completed contribution)
| Member | Development and review ownership | Demonstration | Viva preparation |
| --- | --- | --- | --- |
| 1 | Booking validation, SQL schema/transactions, ownership and staff scope | Citizen request, private slip, staff confirmation | Foreign keys, parameters, rollback, password hashes, authorization |
| 2 | Web interface, Tkinter interface, HTTP client and worker queue | Search/filter, desktop refresh, sign-in handoff, offline error | Inheritance, event loop, threads, Queue, browser/server boundary |
| 3 | Scraping, regex, NumPy/Pandas analytics and charts | Concurrent local import, district reports and exports | None versus zero, futures, groupby, vectorization, Matplotlib/Seaborn |

Every member should make and explain a real change, review another member’s area, run the tests and rehearse the whole project. Update the allocation to match actual work. No signatures or participation claims have been fabricated.

## Contribution record
| Date | Member | Actual change or review | Files / evidence | Peer reviewer |
| --- | --- | --- | --- | --- |
| To complete | Member 1 | To complete after work | To complete | To complete |
| To complete | Member 2 | To complete after work | To complete | To complete |
| To complete | Member 3 | To complete after work | To complete | To complete |

## Demonstration sequence (about 12 minutes)
1. Member 2: explain sample-data scope; browse/filter hospital listings and run the Tkinter directory.
2. Member 1: sign in as a synthetic citizen, choose a future valid slot and submit a pending appointment. Show that anonymous access cannot read the slip.
3. Member 1: sign in as staff, confirm the request and reject an over-capacity bed update. Explain hospital scope.
4. Member 3: trigger the three local HTML targets as superadmin. Explain extraction failures and source timestamps.
5. Member 3: show the district heatmap, fees and census charts. Explain stored reports versus current availability and the illustrative occupancy scenario.
6. Each member: explain one passing regression test, one code concept and one remaining limitation.

## Viva questions and answer cues
1. Why is a dictionary useful for TIME_SLOTS? It maps one accepted label to a canonical start time.
2. Why are weekdays a tuple and valid days a set? The tuple has stable order; the set stores unique membership.
3. Where is inheritance used? Domain models inherit BaseModel and the GUI inherits ttk.Frame. Services also encapsulate behavior through composition.
4. What does the with block guarantee? File/connection cleanup, with transaction commit or rollback determined by success/failure.
5. Why fullmatch rather than search for phone validation? The entire normalized input must satisfy the format.
6. Why use threads for scraping? Network/file waiting can overlap. No measured speedup or CPU parallelism claim is made.
7. Why must workers avoid widgets? Tk events and widget changes belong on the GUI thread; Queue plus after transfers results safely.
8. Why parameterized SQL? Values stay separate from SQL syntax. Authorization is still required.
9. What prevents two active appointments for one slot? The transactional write path and database uniqueness/trigger guards.
10. Why None differs from zero? None means the source did not provide a recognized value; zero explicitly reports no beds.
11. What does Pandas groupby do here? It groups hospital rows by district and calculates aggregates.
12. How is NumPy used? Vectorized geometry and conditional occupancy calculations over arrays.
13. What does Seaborn add to Matplotlib? Statistical plotting helpers; Matplotlib owns figures, axes and image export.
14. Does an admin see every patient? Assigned hospital admins have hospital scope; superadmins have broader access.
15. Is FastAPI Django? No. The syllabus’s alternative is met by the implemented Tkinter GUI.
16. Is the forecast AI? No. It is a fixed illustrative rate, with no trained model or clinical validation.
17. Does this send SMS? No, notifications are simulated and WhatsApp sharing is manual.
18. What remains before real deployment? Verified hospital feeds, operational security and backup/restore, provider integrations and deployment testing.

## Final checklist for the group
Fill identity fields in the report and slides. Run the native GUI acceptance check. Rehearse all three speaking parts. Confirm that the report describes actual work. Include source, report and presentation in the final submission and follow the faculty’s formatting rules.

Native GUI verification machine/date/result: ____________________
