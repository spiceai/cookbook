# Java JDBC Client with Parameterized Queries

Works with `v1.0+`

This guide demonstrates how to use Java to query Spice via the Apache Arrow Flight SQL JDBC driver. The example connects to a local Spice OSS runtime, executes a parameterized query, and fetches results.

## Requirements

- JDK 17 or newer
- [Maven](https://maven.apache.org/) installed
- [Spice CLI](https://docs.spiceai.org/getting-started) installed and Spice OSS runtime available

## Steps

### 1. Clone this repository

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/clients/java
```

### 2. Build the project

```bash
mvn clean compile
```

### 3. Start Spice OSS

In a separate terminal, start the Spice OSS runtime:

```bash
spice run
```

### 4. Run the Java client

```bash
mvn exec:exec \
  -Dexec.mainClass="MessagingServiceApp"
```

Expected output:

```bash
Add-ons by account and service:
addon1
addon2
addon6

Add-ons by add-on type:
addon1
addon2
addon4
addon6
addon8
addon10
```

## Dependency lock

`lockfile.json` records each dependency and build plugin with its SHA-256 checksum. The build fails if a dependency is different from the lock file. After you change `pom.xml`, run `mvn io.github.chains-project:maven-lockfile:5.19.0:generate`.

## Learn more

- [Spice OSS Documentation](https://docs.spiceai.org/)
- [Apache Arrow Flight SQL JDBC](https://arrow.apache.org/java/current/flight_sql_jdbc_driver.html)
