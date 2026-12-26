# HarvestIQ – Design Document

# 1. Project Overview

Client: Tunga Valley Areca Growers' Cooperative Society Ltd.

Project: Arecanut Procurement and Tender Analytics

Location: Shivamogga, Karnataka

Release: Phase 1 – Version 1.0.0

## 1.1 Purpose

The purpose of this project is to develop a data analytics platform for Tunga Valley Areca Growers' Cooperative Society Ltd.

The system will analyse the cooperative's historical transaction data and compare the prices paid to members against the corresponding Shivamogga APMC market prices.

## 1.2 Business Objectives

- Compare member purchase rates with daily market prices.
- Analyse weekly tender performance.
- Calculate tender margins and payment delays.
- Identify members whose supply has declined.
- Provide reliable insights into cooperative performance through a Streamlit dashboard.

## 1.3 Project Scope

The project covers twelve months of cooperative transaction data, from December 2025 to November 2026, along with public market prices and arrivals from Agmarknet.

The solution will include data ingestion, cleaning, validation, analytical tables, business measures, dashboard development and reporting.

Price and arrivals forecasting is outside the scope of Release 1.0.

# 2. Data Flow

Input Files: Twelve monthly cooperative transaction CSV files covering December 2025 to November 2026, along with public Agmarknet daily prices and arrivals data for arecanut at Shivamogga and Sagar APMCs.

Cleaning Steps: Standardise transaction dates, transaction types, arecanut varieties and grades; convert quantities and rates into standard units; identify duplicates and test records; separate advance adjustments; validate columns and reconcile monthly row counts.

Output Tables: Clean member supplies, tender sales, members (codes only), buyers (codes only), arecanut types, calendar and daily public market prices and arrivals.


# 3. Data Sources

## 3.1 Cooperative Transaction Data

The client has provided twelve monthly CSV files covering
December 2025 to November 2026.

These files contain cooperative purchase and tender sale
transactions.

The transaction data will be used to analyse:
- Member supplies and purchase rates.
- Arecanut varieties and grades.
- Transaction quantities and units.
- Tender sales and sale rates.
- Advance adjustments.
- Member payment information.

The original files will be preserved without manual modification.

## 3.2 Public Market Data

Public market data will be collected from Agmarknet
for arecanut at the following APMCs:

- Shivamogga APMC
- Sagar APMC

The required market information includes:
- Minimum wholesale price.
- Maximum wholesale price.
- Modal wholesale price.
- Daily arrivals.
- Market name.
- Commodity variety.
- Market date.

The market data will cover the same twelve-month period
as the cooperative transaction data.

## 3.3 Public Data Sources

The following sources will be considered:

1. CEDA Agri Market Data – Main source for historical data.
2. Agmarknet Portal – Official market reports and gap verification.
3. Open Government Data (data.gov.in) – Additional price data verification.

One main source will be selected for the historical period.
Other sources may be used to verify or fill gaps only when the
source used for each market date is recorded.

The source, download date, market mapping and missing
market days will be documented. Missing days will not be
silently filled or treated as observed market data.

Public market data will never be manually edited.


# 4. Data Cleaning and Transformation

## 4.1 Date Standardisation

- Convert all transaction dates into a standard date format.
- Identify missing or invalid dates.
- Maintain consistent date formats across all monthly files.

## 4.2 Transaction Standardisation

- Standardise transaction types such as purchase and tender sale.
- Standardise arecanut variety names.
- Standardise grade names.
- Maintain mapping rules for inconsistent names.

## 4.3 Quantity and Rate Standardisation

- Convert all transaction quantities into quintals.
- Apply the client's unit conversion rules.
- Convert transaction rates into rupees per quintal.
- Validate quantity and rate calculations.

## 4.4 Duplicate and Invalid Record Handling

- Identify duplicate transactions.
- Identify test and invalid records.
- Set aside records that cannot be reliably corrected.
- Record the reason for every excluded record.

## 4.5 Advance Adjustment Handling

- Keep advance adjustments separate from the original transaction amount.
- Calculate member purchase rates before advance adjustments.
- Preserve the original transaction values for audit purposes.


## 4.6 Business-Specific Rules

- One bag is considered equal to 65 kg.
- Rates below ₹1,000 are interpreted as rates per kg.
- Rates of ₹1,000 or above are interpreted as rates per quintal.
- The rate paid is calculated as the amount before advance adjustment divided by quantity.
- Old crop is compared with the APMC old price wherever published; otherwise, the APMC modal price plus 8% is used.
- Member purchase rates are compared with Shivamogga APMC prices for the same date and arecanut type.
- Tender performance is analysed using Thursday-to-Wednesday tender weeks.
- Non-member supplies (NM) are reported separately.


## 4.7 Data Preservation

- Original raw files will never be modified.
- All corrections will be documented.
- Every input row will be classified as loaded, corrected or set aside.
- Monthly row counts will be reconciled with the original files.


# 5. Database Design

## 5.1 Database Technology

DuckDB will be used as the analytical database.
Cleaned datasets will be stored in Parquet format.

SQL queries will be used to transform raw data into
structured analytical tables.

## 5.2 Proposed Database Tables

The following proposed tables will be created. Their fields must be confirmed against the actual source files before implementation:

# 1. fact_member_supplies

Stores cooperative purchase transactions from members.

Key information:
- Transaction ID
- Transaction date
- Member code
- Arecanut type
- Grade
- Quantity
- Unit
- Purchase rate
- Transaction amount
- Advance adjustment
- Payment date
# 2. fact_tender_sales

Stores weekly tender sale transactions.

Key information:
- Transaction ID
- Tender date
- Tender week
- Arecanut type
- Grade
- Quantity sold
- Sale rate
- Sale amount
- Buyer code

# 3. dim_members

Stores member reference information.

- Member code
- Member status, where available

Only member codes will be used in analytical outputs.

# 4. dim_buyers

Stores buyer reference information.

- Buyer code
- Buyer category, where available

# 5. dim_arecanut_types

Stores standardised arecanut varieties and grades.

- Arecanut type
- Standardised variety name
- Grade
- Original variety mapping

# 6. dim_calendar

Stores calendar information.

- Date
- Day
- Month
- Year
- Week
- Tender week

# 7. fact_market_prices

Stores public APMC market information.

- Market date
- Market name
- Arecanut type
- Minimum price
- Maximum price
- Modal price
- Daily arrivals

## 5.3 Table Relationships

- Member supplies will be linked to members using member codes.
- Member supplies and tender sales will be linked to arecanut types.
- Transaction tables will be linked to the calendar using dates.
- Tender sales will be linked to buyers using buyer codes.
- Market prices will be matched using market date, market, variety and grade where available.

## 5.4 Data Storage

- Raw files will be preserved separately.
- Cleaned datasets will be stored in Parquet format.
- DuckDB will be used to query and transform analytical data.
- SQL transformations will be documented and maintained in the repository.



# 6. Business Measures and Calculations

The system will calculate the following business measures
to analyse cooperative procurement and tender performance.


## 6.1 Member Purchase Price vs Market Price

Calculate the actual rate paid to members per quintal
before advance adjustment.

Rate Paid per Quintal =
Amount Before Advance Adjustment / Quantity in Quintals

Compare the member purchase rate with the Shivamogga
APMC modal price for the same date and arecanut type.

For old crop:
- Use the APMC old price wherever published.
- If the APMC old price is unavailable, use the modal
  price plus 8%.

Price Difference =
Member Purchase Rate - Applicable APMC Price

Positive values indicate a higher rate paid by the
cooperative, while negative values indicate a lower rate.



## 6.2 Tender Price vs Market Price

Compare tender sale prices with the corresponding
APMC market prices for the same week and arecanut type.

Tender weeks will follow the Thursday-to-Wednesday rule.

The comparison will use the available APMC market data
for the relevant week and arecanut type, using an agreed
weekly comparison method. Missing market days will be
documented and will not be silently filled. The precise
aggregation method will be confirmed before implementation.



## 6.3 Tender Margin

Calculate the difference between the tender sale price
and the average rate paid for the same arecanut type
during the previous four weeks.

Tender Margin =
Tender Sale Price - Average Purchase Rate of Previous Four Weeks

The calculation will be performed separately by
arecanut type.


## 6.4 Days to Pay Members

Calculate the number of days between the relevant
transaction date and the actual payment date.

Days to Pay = Payment Date - Transaction Date

The payment date field must be confirmed against the
source files before implementation.

Records with missing or invalid payment dates will be
identified and reported separately. No payment date
will be assumed or generated.

## 6.5 Member Supply Analysis

Calculate the total quantity supplied by each member
during the reporting period.

Analyse member supply by year and branch, subject to the
availability and confirmation of these fields in the source data.

## 6.6 Members with Reduced Supply

Identify members whose supply has decreased by 50%
or more.

The comparison period and baseline must be confirmed
with the client before this calculation is implemented.

The output will list member codes only. Farmer names
and phone numbers will not appear in reports or dashboards.

## 6.7 Advance Adjustment Analysis

Keep advance adjustments separate from the actual
purchase rate calculation.

The comparison with APMC prices will use the rate
before advance adjustment.

## 6.8 Analysis by Arecanut Type

All major business measures will be analysed separately
by arecanut type to identify differences in cooperative
performance across varieties.


# 7. Data Validation and Quality Checks

Data validation will be performed on every column present
in each input dataset whenever the data pipeline runs.
Field-specific rules will be applied according to the actual
source columns and confirmed business requirements.

## 7.1 Transaction Data Validation

The following checks will be performed:

- Check transaction IDs for missing values where the source file contains a transaction ID field.
- Transaction dates must be valid.
- Transaction types must follow approved categories.
- Quantities must be positive.
- Units must belong to recognised categories.
- Rates must be positive and valid.
- Member codes must follow expected formats where applicable.
- Check payment dates for valid values where a payment date field is present; confirm the correct field before calculating payment delays.
- Advance adjustments must be checked for valid values.
- Arecanut varieties and grades must follow standard mappings.

## 7.2 Duplicate and Test Record Checks

- Identify exact duplicate transactions.
- Identify test records.
- Set aside duplicate and test records.
- Record the reason and number of affected rows.

## 7.3 Public Market Data Validation

- Check for missing market dates.
- Check for duplicate market, variety and date combinations.
- Verify that minimum price does not exceed modal price.
- Verify that modal price does not exceed maximum price.
- Check that prices are positive.
- Verify price and arrival units.
- Record missing market days separately.

## 7.4 Row Reconciliation

Every input row must be accounted for as:

1. Loaded successfully.
2. Loaded with a documented correction.
3. Set aside with a recorded reason.

Monthly row counts will be reconciled with the original files.

## 7.5 Validation Failure Handling

Mandatory validation failures will stop the pipeline
with a clear error message.

All validation results and exceptions will be documented
in the data quality note.

## 7.6 Validation Tools

Pandera or Great Expectations will be used to implement
the data validation rules.


# 8. Dashboard Design

The HarvestIQ dashboard will provide an overview of
arecanut procurement, tender sales and market performance.

## 8.1 Dashboard Overview

The dashboard will include the following key indicators:

- Total procurement quantity (quintals).
- Total procurement value.
- Average procurement rate per quintal.
- Total tender sales quantity.
- Average tender sale price.
- Tender margin.

## 8.2 Procurement Analysis

The procurement section will show:

- Procurement quantity by month.
- Procurement quantity by arecanut type.
- Procurement by branch.
- Average purchase rate trends.
- Member-wise supply analysis using member codes.

## 8.3 Market Price Comparison

The market analysis section will show:

- Cooperative purchase rates versus Shivamogga APMC modal prices.
- Tender prices versus weekly APMC market prices.
- Price trends by arecanut type.
- Old crop price comparisons using the agreed business rule.

## 8.4 Tender Analysis

The tender section will show:

- Tender quantity by week.
- Highest bid and accepted price.
- Tender price trends.
- Tender margin by arecanut type.

## 8.5 Member Analysis

The member analysis section will show:

- Member-wise procurement quantity.
- Members with a supply decline of 50% or more.
- Member supply trends across client-approved comparison periods.
- Member-level analysis using member codes only.

## 8.6 Filters

The dashboard is expected to support filters for:

- Date range.
- Arecanut type.
- Branch.
- Member code.
- Tender week.

## 8.7 Privacy

Farmer names and mobile numbers will not be displayed
in the dashboard. Member codes will be used for
member-level analysis.


# 9. Reports and Deliverables

The project will produce the following deliverables:

## 9.1 Interactive Dashboard

A Streamlit dashboard covering:

- Procurement performance.
- Tender sales performance.
- Market price comparisons.
- Member supply analysis.
- Key business measures and trends.

## 9.2 Findings Report

A findings report of maximum six pages covering:

- Key procurement trends.
- Arecanut price comparisons with public market data.
- Tender performance and margins.
- Member supply patterns.
- Important observations and business insights.

## 9.3 Data Quality Note

The data quality note will document:

- Original input row counts.
- Successfully loaded rows.
- Rows loaded with corrections.
- Rows set aside with reasons.
- Missing and invalid values.
- Duplicate and test records.
- Public market data coverage and missing dates.
- Validation results and known limitations.

## 9.4 Reproducible Pipeline

The project will provide:

- A documented data processing pipeline.
- DuckDB and Parquet-based data storage.
- Documented SQL calculations.
- Validation checks.
- A reproducible build process.
- Instructions for running the project.

## 9.5 Documentation

Project documentation will include:

- Data flow and architecture.
- Database table definitions.
- Business rules and calculations.
- Data validation rules.
- Known assumptions and limitations.
- Setup and execution instructions.


# 10. Open Questions, Assumptions and Client Approval

The following points require clarification or confirmation
from the client before final implementation.

## 10.1 Open Business Questions

1. Should Saraku and Gorabalu be compared with public
   market prices despite limited market data availability?

2. How should transactions containing an advance adjustment
   but no corresponding supply quantity be handled?

3. Should Chali be treated as a separate arecanut type?

4. Which comparison period should be used to identify
   members whose supply has declined by 50% or more?

5. Which payment date field should be treated as the
   final payment date when calculating payment days?

6. Which public market data source should be selected
   as the primary source for the 12-month analysis?

## 10.2 Working Assumptions

- Original transaction files will remain unchanged.
- All quantities will be standardised to quintals.
- One bag will be treated as 65 kg, as specified in the BRD.
- Rates below ₹1,000 will be interpreted as per kg;
  other rates will be interpreted as per quintal.
- Non-member supplies will be reported separately.
- Tender weeks will run from Thursday to Wednesday.
- Farmer names and mobile numbers will not appear
  in dashboard outputs, reports, screenshots, logs or committed files.
- Raw transaction files will be kept out of version control.

These assumptions remain subject to client confirmation
where clarification is required.

## 10.3 Client Approval

The design document will be shared with the client
for review and written approval.

Development beyond the first data slice will remain
paused until written approval or written permission
to proceed is received.

The following details will be recorded:

- Date design document submitted.
- Client feedback and requested changes.
- Approval or written permission date.
- Approved design version.

## 10.4 Change Management

Any changes to approved business rules, calculations,
data structures or dashboard requirements will be
documented in the project decisions log.

Changes affecting the agreed scope will be reviewed
with the client before implementation.

# 11. Technical and Reproducibility Requirements

## 11.1 Technology Stack

The project will use the following technology stack:

- Python 3.11 or later for data processing.
- DuckDB for analytical queries.
- Parquet for structured data storage.
- Polars or pandas for data transformation.
- Pandera or Great Expectations for data validation.
- Streamlit for dashboard development.
- Docker for environment consistency.
- GitHub Actions for automated testing and pipeline checks.

## 11.2 Reproducibility

- The pipeline must produce consistent results when executed multiple times on the same input data.
- The project should support rebuilding the processed outputs through documented execution steps.
- Automated tests must cover data validation rules and business calculations.
- Raw source files must remain unchanged.
- Raw transaction files containing farmer information must not be committed to version control.
- Data processing decisions and changes must be documented in the project decision log.

## 11.3 Delivery Requirements

The project deliverables will include:

- Version-controlled source code.
- A working Streamlit dashboard.
- Processing and validation logs covering all twelve monthly files.
- A data quality and exception report.
- Final design documentation.
- Business findings report.
- Release notes.
- A demonstration video of up to eight minutes.

## 11.4 Development and Review Process

- Development changes should be submitted through reviewed pull requests.
- Each team member should use their own GitHub account for commits.
- Development beyond the first data slice must remain paused until written client approval or written permission is received.
- The project must include documented setup and execution instructions.
