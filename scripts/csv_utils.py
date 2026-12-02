"""A set of utility functions for creating and populating CSV files.

Author: Andrew Forys
github.com/AndrewForys
"""

import csv

def create_csv_file(filename, headers:list, file_path=None):
    """Creates a CSV file with the specified headers.

    Args:
        filename (str): The name of the CSV file to create. This must be unique.
        headers (list): A list of strings representing the column headers.
        file_path (str): The directory path where the CSV file will be created. Defaults to the current directory.

    Returns:
        None
    """
    if file_path is None:
        file_path = f'./{filename}'

    with open(file_path, mode='x', newline='') as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(headers)

def main():
    """Main function for testing the CSV utility functions."""
    # Example usage of create_csv_file
    filename = 'example.csv'
    headers = ['Name', 'Age', 'City']

    try:
        create_csv_file(filename, headers)
        print(f"CSV file '{filename}' created successfully with headers: {headers}")
    except FileExistsError:
        print(f"CSV file '{filename}' already exists. Please choose a different filename.")

if __name__ == "__main__":
    main()