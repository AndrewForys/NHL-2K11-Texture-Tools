"""A set of utility functions for creating and populating CSV files.

Author: Andrew Forys
github.com/AndrewForys
"""

import csv


def create_csv_file(path, headers:list):
    """Creates a CSV file with the specified headers.

    Args:
        path (str): The path of the CSV file to create. It must not already exist.
        headers (list): A list of strings representing the column headers.

    Returns:
        None
    """
    with open(path, mode='x', newline='') as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(headers)


def append_row_to_csv(path, row:list):
    """Appends a row of data to an existing CSV file.

    Args:
        path (str): The path of the CSV file to append to.
        row (list): A list of values representing the row to append.

    Returns:
        None
    """
    with open(path, mode='a', newline='') as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(row)


def csv_to_string(path, mod_func=None):
    """Converts the contents of a CSV file to a string
    with each field and record separated by a space.

    Args:
        path (str): The path of the CSV file to read.
        mod_func (callable, optional): A function to modify each record before converting to string. Defaults to None.

    Returns:
        str: A string representation of the CSV file's contents.
    """
    with open(path) as csv_file:
        reader = csv.reader(csv_file)
        next(reader)  # Skip the header row
        out_string = ""
        for record in reader:
            if mod_func:
                record = mod_func(record)
            out_string += " ".join(str(field) for field in record) + " "
        return out_string.strip()  # Remove the trailing newline character


def record_to_string(csv_file, record, mod_func=None):
    """Converts a single CSV record to a string with each field separated by a space.

    Args:
        record (list): A list of values representing the CSV record.
        mod_func (callable, optional): A function to modify the record before converting to string. Defaults to None.

    Returns:
        str: A string representation of the CSV record.
    """
    with open(csv_file) as csv_file:
        rows = list(csv.reader(csv_file))
        record_string = ""
        if mod_func:
            rows[record] = mod_func(rows[record])
        record_string += " ".join(str(field) for field in rows[record]) + " "
    return record_string.strip()


def get_length_of_csv(csv_file):
    """Returns the number of records in a CSV file, excluding the header row.

    Args:
        csv_file (str): The path of the CSV file to read.

    Returns:
        int: The number of data records in the CSV file.
    """
    with open(csv_file) as csv_file:
        reader = csv.reader(csv_file)
        next(reader)  # Skip the header row
        return sum(1 for row in reader)


def get_field(csv_file, record, field_index):
    """Returns the value of a specific field in a CSV record.

    Args:
        csv_file (str): The path of the CSV file to read.
        record (int): The index of the record (row) to access.
        field_index (int): The index of the field (column) to access.

    Returns:
        str: The value of the specified field in the specified record.
    """
    with open(csv_file) as csv_file:
        rows = list(csv.reader(csv_file))
        return rows[record][field_index]


def main():
    """Main function for testing the CSV utility functions."""
    # Example usage of create_csv_file
    path = 'example.csv'
    headers = ['Name', 'Age', 'City']

    try:
        create_csv_file(path, headers)
        print(f"CSV file '{path}' created successfully with headers: {headers}")
    except FileExistsError:
        print(f"CSV file '{path}' already exists. Please choose a different path.")

    # Example usage of append_row_to_csv
    row = ['Alice', 30, 'New York', 'USA']
    row2 = ['Bob', 25, 'Los Angeles']
    try:
        append_row_to_csv(path, row)
        print(f"Row appended to CSV file '{path}': {row}")
        append_row_to_csv(path, row2)
        print(f"Row appended to CSV file '{path}': {row2}")
    except FileNotFoundError:
        print(f"CSV file '{path}' not found. Please create it first.")

    # Example usage of csv_to_string
    try:
        csv_string = csv_to_string(path)
        print(f"Contents of CSV file '{path}':\n{csv_string}")
    except FileNotFoundError:
        print(f"CSV file '{path}' not found.")

    # Example usage of record_to_string
    print(f"String representation of record: {record_to_string(path, 1)}")
    print(f"String representation of record: {record_to_string(path, 2)}")

    # Example usage of get_length_of_csv
    print(get_length_of_csv(path))

    # Example usage of get_field
    print(get_field(path, 1, 0))  # Should print 'Alice'


if __name__ == "__main__":
    main()