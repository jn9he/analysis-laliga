import csv
import openpyxl

# Load the multi-page Excel workbook
workbook = openpyxl.load_workbook('/Users/joshnghe/Desktop/csu/fall2026/Project Work/football-analytics/PitchPulse/data/StatsBomb/StatsBomb_Data_Dictionary_Schema.xlsx')

# Loop through every sheet in the workbook
for sheet_name in workbook.sheetnames:
  sheet = workbook[sheet_name]

  # Create a unique CSV file for each sheet
  with open(f'{sheet_name}.csv', 'w', newline='', encoding='utf-8') as csvfile:
    writer = csv.writer(csvfile)

    # Read rows and write to the CSV file
    for row in sheet.iter_rows(values_only=True):
      writer.writerow(row)