def recover(table, journal):
    records = table.read()
    cut = len(records)
    for number, packet in journal.scan():
        if 1 <= number <= cut:
            if records[number - 1] != packet:
                raise ValueError('overlapping log disagrees with table')
            continue
        if number != len(records) + 1:
            raise ValueError('missing journal page')
        records.append(packet)
    return records
