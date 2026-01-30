import argparse
import sys
from pathlib import Path
from parser import Parser

def main():
    parser = argparse.ArgumentParser(description="Parse bank statement PDFs and extract tables.")
    group = parser.add_mutually_exclusive_group(required=False)
    group.add_argument('-f', '--file', help="Path to the PDF file to parse")
    group.add_argument('-d', '--directory', help="Path to the directory containing PDF files to parse")
    args = parser.parse_args()

    pdf_paths = []

    if args.file:
        pdf_paths = [Path(args.file)]
        dir_path = pdf_paths[0].parent
        abs_dir_path = dir_path.absolute()

    elif args.directory:
        dir_path = Path(args.directory)
        abs_dir_path = dir_path.absolute()

        if not dir_path.is_dir():
            print(f"Error: {args.directory} is not a directory")
            sys.exit(1)

        pdf_paths = list(dir_path.glob('*.pdf'))

        if not pdf_paths:
            print(f"No PDF files found in {args.directory}")
            sys.exit(1)

    else:
        # Default to current working directory
        dir_path = Path('.')
        abs_dir_path = dir_path.absolute()
        pdf_paths = list(dir_path.glob('*.pdf'))

        if not pdf_paths:
            print("No PDF files found in current directory")
            sys.exit(1)

    print("Input:")
    print("PDFs: ", pdf_paths)
    print("Directory: ", dir_path)
    print("Absolute Directory: ", abs_dir_path)

    for pdf in pdf_paths:
        try:
            print(f"Processing file: {pdf}")
            p = Parser(pdf.absolute())
            print(f"Detected bank: {p.bank_name}")
            df = p.extract_data()
            summary = p.verify(df)

            csv_path = abs_dir_path.joinpath(f"{pdf.stem}.csv")
            summary_path = abs_dir_path.joinpath(f"{pdf.stem}-summary.txt")

            if df.empty:
                print(f"No bank statement table found for {pdf.name}.")
            else:
                df.to_csv(csv_path, index=False)
                print(f"Extracted tables saved into {csv_path}.")
                
                with open(summary_path, "w") as f:
                    f.write(summary)
                print(f"Summary saved into {summary_path}.")

        except Exception as e:
            print(f"Error processing {pdf}: {e}")

if __name__ == "__main__":
    main()
