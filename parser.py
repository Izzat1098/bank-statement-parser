from pathlib import Path
from types import NoneType
from unittest.mock import patch
from camelot.io import read_pdf
from pandas import DataFrame, concat
import pandas as pd
import re
from datetime import datetime


class Parser():
    def __init__(self, pdf_path: Path, bank_name: str = ""):
        self.pdf = pdf_path
        self.tables = read_pdf(str(pdf_path), pages="all", flavor='stream')
        self.begin_balance = 0

        if not bank_name:
            if self.find_bank() is None:
                self.bank_name = "Maybank"

    def find_bank(self):
        if not self.tables:
            raise ValueError("No tables found in the PDF.")
        
        first_page = self.tables[0].df
        for index, row in first_page.iterrows():
            row_string = ' '.join(row.astype(str))
            if "maybank" in row_string.lower():
                self.bank_name = "Maybank"
                return "Maybank"
            elif "cimb" in row_string.lower():
                self.bank_name = "CIMB"
                return "CIMB"
        return None
    
    @staticmethod
    def get_values(data) -> str:
        """Check the data (list of pd series) for values based on currency format: 123,456,789.12 """
        pat = r'^(\d{1,3},)*\d{1,3}.\d{2}$'
        for i in range(len(data)):
            if re.match(pat, data[i]):
                return data[i]
        return ""
    
    @staticmethod   
    def is_date(data: str) -> bool:
        """Check if data is date in form of: 01/01/20 or 10/10/20"""
        pat = r'^(0[1-9]|[12][0-9]|3[01])/(0[1-9]|1[0-2])/\d{2}$'
        return True if re.match(pat, data) else False
    
    @staticmethod
    def has_string(data, strings: list[str]) -> bool:
        """Check if data has any string data"""
        if isinstance(data, str):
            data_string = data.lower()
        elif isinstance(data, pd.Series):
            data_string = ' '.join(data.fillna('').astype(str)).lower()
        else:
            print(f"data type not supported: {type(data)}")
            return False

        for string in strings:
            if string in data_string:
                return True
        return False
    

    @staticmethod
    def combine_tables(tables) -> DataFrame:
        """Combine all tables into a df"""
        comb_df = DataFrame()
        for table in tables:
            df = table.df
            comb_df = df if comb_df is None else concat([comb_df, df], ignore_index=True)
        return comb_df


    def extract_data(self) -> DataFrame:
        """Main function to extract bank statement data"""
        if not self.tables:
            raise ValueError("No tables found in the PDF.")
        
        extracted_df = self.combine_tables(self.tables)
        if extracted_df.empty:
            return pd.DataFrame()
        
        data_cols = DataFrame(columns=["Date", "Description", "Amount", "Balance"])
        data = self._extract(extracted_df)
        data_df = concat([data_cols, DataFrame(data, columns=data_cols.columns)], ignore_index=True)
        cleaned_df = self._clean_data(data_df)
        return cleaned_df


    def _extract(self, df: DataFrame) -> list:
        """Logic for extraction data into a list of dicts"""
        header_found = False
        beginning_bal_found = False
        date_row = 0
        new_row = None
        rows = []

        for i, (index, row) in enumerate(df.iterrows()):

            if not header_found:
                if self.has_string(row, ["entry date"]):
                    header_found = True
                    continue

            if not beginning_bal_found:
                if self.has_string(row, ["beginning balance"]):
                    beginning_bal_found = True
                    self.begin_balance = self._clean_balance(self.get_values(row))
                    continue


            if row[0] == "29/05/25":
                a = 1

            if header_found and self.has_string(row[0], ["perhatian", "perhati", "note"]):
                # end of current page. Reset all flags
                if new_row:
                    rows.append(new_row)
                header_found = False
                new_row = None
                date_row = 0
                continue

            elif header_found and self.is_date(row[0]):
                # found date entry
                date_row = i

                # append the existing row
                if new_row:
                    rows.append(new_row)

                # create new entry
                # find any missing cell
                missing = float('inf')
                for i in range(len(row)):
                    if row[i] == "":
                        missing = i

                _date = row[0]
                _desc = row[1] if missing > 1 else row[2]
                _amt = row[2] if missing > 2 else row[3]
                _bal = row[3] if missing > 3 else row[4]

                new_row = {
                    "Date": _date,
                    "Description": _desc,
                    "Amount": _amt,
                    "Balance": _bal
                }

            elif header_found and row[0] == "" and i <= date_row + 3 and new_row:
                # continuation of description
                new_row["Description"] += ". " + row[1]

            elif header_found and row[0] == "" and row[1] != "" and date_row == 0:
                # case where descriptions continued from prev page
                if not new_row:
                    new_row = {
                        "Date": "",
                        "Description": row[1],
                        "Amount": "",
                        "Balance": ""
                    }
                else:
                    new_row["Description"] += ". " + row[1]

        return rows


    @staticmethod
    def _clean_amount(data: str) -> float:
        _data = data.replace(",", "")
        if "-" in _data:
            val = float(_data.replace("-", ""))
            return -val
        elif "+" in _data:
            val = float(_data.replace("+", ""))
            return val
        else:
            return float(_data)

    @staticmethod
    def _clean_balance(data: str) -> float:
        _data = data.replace(",", "")
        return float(_data)


    def _clean_data(self, data: DataFrame) -> DataFrame:
        """Clean extracted data"""
        cleaned = []

        for _, row in data.iterrows():
            if row["Date"] != "":
                _date = datetime.strptime(row["Date"], "%d/%m/%y").date()
                _desc = row["Description"]
                _amt = self._clean_amount(row["Amount"])
                _bal = self._clean_balance(row["Balance"])

                cleaned.append({
                    "Date": _date.strftime("%#d-%b-%y"),
                    "Description": _desc,
                    "Amount": _amt,
                    "In": _amt if _amt > 0 else "",
                    "Out": -_amt if _amt < 0 else "",
                    "Balance": _bal
                })
            else:
                cleaned[-1]["Description"] += ". " + row["Description"]


        cleaned_df = DataFrame(cleaned, columns=["Date", "Description", "In", "Out", "Amount", "Balance"])
        return cleaned_df
    

    def verify(self, data: DataFrame) -> str:
        """Verify the summation of amounts against balance"""
        total_in = pd.to_numeric(data["In"], errors="coerce").sum()
        total_out = pd.to_numeric(data["Out"], errors="coerce").sum()
        last_balance = data["Balance"].iloc[-1]

        msg = f"Source PDF: {self.pdf}\n"
        msg += f"Bank: {self.bank_name}\n\n"
        msg += f"Beginning Balance: {str(self.begin_balance)}\n"
        msg += f"Number of Transactions: {len(data)}\n"
        msg += f"Total In: {str(total_in)}\n"
        msg += f"Total Out: {str(total_out)}\n"
        msg += f"Ending Balance: {str(last_balance)}\n"

        if self.begin_balance + total_in - total_out != last_balance:
            warning = f"!!WARNING!! Ending Balance NOT tally with transactions done !!WARNING!!\n"
            msg += warning
            print(warning)

        return msg



    

