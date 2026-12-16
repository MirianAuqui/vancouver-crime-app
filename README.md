# vancouver-crime-app

# Before, During and After COVID: Eight Years of Crime in Vancouver

**Name:** Mirian Auqui

**Course:** IE 6600: Computation and Visualization · MSDAE Northeastern University

**Live app:** https://vancouver-crime-app.onrender.com

**Repository:** https://github.com/MirianAuqui/vancouver-crime-app

## WHAT THIS APP IS ABOUT

This app asks how reported crime in Vancouver changed before, during and after the COVID-19
pandemic, and when and where it concentrates. It continues my Project 1 data story, but this time
the reader can explore the data on their own instead of following a fixed story. I used the Vancouver
Police Department's GeoDASH Open Data from 2018 to 2025, which together contain 299,448 reported
incidents, and the official neighbourhood boundaries from the City of Vancouver Open Data portal for
the map.

## HOW I BUILT IT

I used AI as an assistant for the Python part of the project, especially to help me write the
Streamlit code and to fix errors during the deployment. I reviewed every step myself and tested the
app locally and on the live URL before submitting.

In a Jupyter notebook I merged the eight yearly files and kept only the six columns the app needs
(date, hour, crime type, neighbourhood, latitude and longitude), which reduced the file from 44 MB to
about 21 MB. I removed the fake "unknown location" points that VPD places at 312 Main Street and
labelled them as "Unknown" neighbourhood, so they would not make Strathcona look worse than it is.
I then uploaded the CSV and the neighbourhood GeoJSON to my AWS S3 bucket.

The app reads both files from S3 at runtime with boto3, so no data is stored in this repository.
The loading is cached with `@st.cache_data`, so the file is downloaded only once and not on every
click. My AWS credentials are not in the code: they are saved as environment variables on Render.
Because the free Render instance only has 512 MB of memory, I load only the columns the charts use
and store text columns as categories.

## WHAT THE READER CAN DO

- **Choose a crime type, neighbourhoods and a year range.** These three filters update every chart,
  and the filtered data can be downloaded as a CSV.
- **Trend over time.** I used a line chart because the question is about change over time, and
  position on a common scale is the most accurate channel. The reader can highlight the period
  before, during or after COVID, and the chart shows the average per month inside that period.
- **Comparison.** A sorted horizontal bar chart compares neighbourhoods or crime types. The bars start
  at zero, and the selected neighbourhoods keep the same colours as in the line chart, so the reader
  does not need to decode a new legend.
- **When incidents happen.** A heatmap of weekday by hour uses a sequential blue scale, because
  the values go from low to high.
- **Where crime changed.** An interactive map shows the percentage change by neighbourhood between
  the first and last year selected. I mapped a rate instead of counts, so busy neighbourhoods do not
  look worse just because they are big, and I used a diverging red-blue scale centred on 0, with
  blue for decreases and red for increases.

For the colours I used a colour-blind safe palette based on Okabe-Ito and avoided using red and green
together.

## WHAT I FOUND

- **Crime stayed lower after COVID.** Incidents in 2024–25 were 28% below 2018–19.
- **22 of 24 neighbourhoods are still below their pre-COVID numbers.** Only Renfrew-Collingwood and
  Sunset grew.
- **Biggest drops:** Theft from Vehicle (−64%), Theft of Bicycle (−62%) and B&E Residential (−60%).
- **The busiest time of the week is Friday between 5 and 7 pm.**

## WHAT I NEED TO BE CAREFUL ABOUT

- **Locations are approximate.** VPD shifts the coordinates for privacy, so they are not exact places.
- **Missing times.** VPD does not publish the time of Offence Against a Person or Homicide, so they
  do not appear in the heatmap. Incidents without an exact time are often recorded at 00:00, which
  inflates the midnight column.
- **Counts, not rates.** I do not have population per neighbourhood, so I compare counts and
  percentage change, not crime rates.

## HOW TO RUN IT LOCALLY

```bash
pip install -r requirements.txt
streamlit run app.py
```

This needs AWS credentials with read access to the S3 bucket, for example configured with
`aws configure`.

## BIBLIOGRAPHY

1. City of Vancouver. (2025). Local area boundary [Data set]. City of Vancouver Open Data Portal.
   https://opendata.vancouver.ca/explore/dataset/local-area-boundary/
2. Vancouver Police Department. (2025). Crime data, 2018–2025 [Data set]. GeoDASH Open Data.
   https://geodash.vpd.ca/opendata/
