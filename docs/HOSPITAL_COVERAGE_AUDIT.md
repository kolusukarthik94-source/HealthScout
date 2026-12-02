# Hospital coverage audit — 29 October 2026

## Finding and correction
AIIMS Mangalagiri was missing from the reviewed register. This was a directory coverage gap, not a radius-filter error. It is now included in the running HealthScout database and public offline pack as OFF-AP-AIIMS-MG. Beds remain unknown; no doctors, staff access, ratings or booking slots were invented.

Identity/contact: https://www.aiimsmangalagiri.edu.in/
Campus coordinates: government project-site document, page 5:
https://environmentclearance.nic.in/writereaddata/Online/EDS/07_Aug_2018_1039181539IUJZK4TAdditionalattachments.pdf

The coordinate source is an older campus-site document, cross-checked against the current official website's campus map. Coordinates are approximate site coordinates, not a verified entrance.

After installation and server restart, the actual nearby API returned AIIMS Mangalagiri at 9.96 km from a synthetic Vijayawada city-centre origin (16.5062, 80.6480), within a 40 km search. This is NOT the user's GPS position or travel distance.

## Scope tested
- 84 reviewed hospitals at every supported radius: 2, 5, 10, 15, 20, 25, 30, 35, 40, 45 and 50 km. All 924 API result sets matched independently calculated expected membership, including each hospital at its own position.
- 34 Python tests passed across directory import preservation, public/unknown-bed behavior, offline pack and nearby filtering. Offline directory and service-worker JavaScript tests also passed.
- All 557,976 stored place coordinates checked for valid India bounds and used in coverage calculations against all 84 reviewed hospital locations.
- All 55,760 optional public hospital coordinates checked for bounds and duplicate IDs: no invalid coordinates or duplicate IDs found. Valid coordinates do not establish real-world accuracy, hospital identity, current operation or quality.
- 74 distinct official source URLs requested: 63 returned HTTP 200; 11 need follow-up due redirects, server errors, TLS/network issues or timeouts. HTTP 200 is a reachability check, not a fresh content/clinical verification. No failing-source hospital was automatically deleted or relabelled fake.

## Actual reviewed-directory coverage
- Within 2 km: 427 of 557,976 stored places (0.08%).
- Within 10 km: 4,818 of 557,976 stored places (0.86%).
- Within 40 km: 48,052 of 557,976 stored places (8.61%).
- Within 50 km: 71,036 of 557,976 stored places (12.73%).

This is coverage of saved GeoNames places, not population coverage or a count of all Indian cities. The database cannot find hospitals that have never been imported. The reviewed register is a small curated directory (84 hospitals, 58 cities), not a comprehensive nationwide hospital inventory. Unreviewed public-map entries remain an explicit user choice.

A permanent regression test now checks every reviewed hospital at all supported radii. Emergency search now explicitly warns that nearby hospitals can be missing from the reviewed directory. An exhaustive check of every real hospital and every possible GPS point is not possible from the current datasets.

## Source URLs requiring follow-up
- https://aiimspatna.edu.in/contact — 307
- https://dehradun.gov.in/public-utility-category/hospitals/ — 503
- https://dhs.andamannicobar.gov.in/HealthInstitute — URLError; unreachable during this check, not proof hospital is invalid
- https://ghp.py.gov.in/contact-us — URLError; unreachable during this check, not proof hospital is invalid
- https://gmchassam.gov.in/ — URLError; unreachable during this check, not proof hospital is invalid
- https://jipmer.edu.in/contact-us — URLError; unreachable during this check, not proof hospital is invalid
- https://pgimer.edu.in/PGIMER_PORTAL/PGIMERPORTAL/GlobalPages/JSP/Page_Data.jsp?dep_id=388 — URLError; unreachable during this check, not proof hospital is invalid
- https://rimsranchi.ac.in/about.php — URLError; unreachable during this check, not proof hospital is invalid
- https://www.goa.gov.in/department/goa-medical-college-and-hospital/ — 500
- https://www.ipgmer.gov.in/contact — URLError; unreachable during this check, not proof hospital is invalid
- https://www.rmlh.mohfw.gov.in/Index1.aspx?langid=1&lev=1&lid=236&lsid=1231 — URLError; unreachable during this check, not proof hospital is invalid

## Voice and device testing
No voice settings were changed. Real offline GPS acquisition, microphone recognition and audible TTS still require the user-assisted device test; API/location simulations do not establish that those hardware/provider services work without internet.
