
# Airport Counts ETL

Joines airport and country files to be saved as the number of large airports for each country.

![Architecture](assets/architecture.jpg)

## Build, run, and test

'''bash
docker build -t airport-etl .
docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" airport-etl
docker run --rm airport-etl python -m pytest -v
```

## Output

Saved to 'output/airport_counts.csv' on the host directory. Expected result: 'expected_output/airport_counts.csv'. Each run prints a summary with records read, records rejected, rows written, and elapsed time.

## Transformations

1. Remove any repeated airport ids
2. Reject rows with blank or unknown country codes

3. Keep large airports
4. Join country names and count airports per country

## Optional: load into MySQL

Copy .env.example or .env and set a password.

```bash
cp .env.example .env
docker network create airport-net
docker run -d --name airport-mysql --network airport-net --env-file .env mysql:8.4
sleep 60
docker run --rm --network airport-net --env-file .env -v "$(pwd)/output:/app/output" airport-etl
docker exec airport-mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE" -e "SELECT * FROM airport_counts LIMIT 10"'
docker rm -f airport-mysql
docker network rm airport-net
```

## Run the published image

```bash
docker run --rm --platform linux/amd64 -v "$(pwd)/output:/app/output" ghcr.io/kadiecameron7/airport-etl:1.0.0
```

## Data Source

OurAirports, https://github.com/davidmegginson/ourairports-data
Libraries: pandas, pytest, PyMySQL

Code license: MIT, see `LICENSE`.
