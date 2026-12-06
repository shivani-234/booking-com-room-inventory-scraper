# Availability Analysis

## 1. Objective

Determine how Booking.com communicates room availability
for a selected property and a one-night booking.

## 2. Availability Evidence

Prioritize explicit evidence from the rendered page:

1. Explicit room quantity.
2. Explicit availability or sold-out message.
3. Quantity selector, with a capped-count warning where applicable.
4. No reliable evidence: do not invent a count.

## 3. Availability Status Rules

| Status | Condition |
|---|---|
| ok | Positive count supported by visible evidence |
| sold_out | Room category exists but is explicitly unavailable |
| no_rooms_listed | Page loads but no room categories are listed |
| error | Page cannot be inspected reliably |

## 4. Count Accuracy

- Do not interpret missing values as zero.
- Do not treat guest capacity as room inventory.
- Do not assume a dropdown maximum equals actual hotel inventory.
- Record whether a count is capped.
- Retain the source of every extracted count.

## 5. Price Accuracy

- Record only prices associated with the corresponding room.
- Confirm the currency.
- Determine whether the price is per night.
- Do not confuse a total booking price with a nightly price.
- Leave the price empty when it cannot be determined reliably.

## 6. Failure Handling

- Retry an unsuccessful date no more than three times.
- Wait at least three seconds between page loads.
- Log the date, error, and retry attempt.
- Stop if an access challenge appears.
- Never fabricate missing availability.

## 7. Conclusion

[Complete after reviewing the actual inspection output.]