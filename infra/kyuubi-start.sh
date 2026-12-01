#!/bin/bash
set -eu
umask 077
cat > "$KYUUBI_CONF_DIR/kyuubi-defaults.conf" <<EOF
kyuubi.frontend.protocols THRIFT_BINARY,REST
kyuubi.frontend.bind.host 0.0.0.0
kyuubi.authentication NONE
kyuubi.engine.share.level CONNECTION
kyuubi.engine.type SPARK_SQL
kyuubi.session.engine.initialize.timeout PT180S
spark.master local[2]
spark.driver.memory 768m
spark.driver.extraJavaOptions -XX:ActiveProcessorCount=2
spark.ui.enabled false
spark.sql.shuffle.partitions 2
spark.sql.session.timeZone UTC
spark.sql.catalogImplementation in-memory
spark.sql.extensions org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions
spark.jars /lab-jars/iceberg-spark-runtime-4.0_2.13-1.10.1.jar,/lab-jars/iceberg-aws-bundle-1.10.1.jar,/lab-jars/mysql-connector-j-9.4.0.jar
spark.sql.catalog.lab org.apache.iceberg.spark.SparkCatalog
spark.sql.catalog.lab.type jdbc
spark.sql.catalog.lab.uri jdbc:mysql://mysql:3306/lab?sslMode=DISABLED&allowPublicKeyRetrieval=true&connectionTimeZone=UTC
spark.sql.catalog.lab.jdbc.user lab
spark.sql.catalog.lab.jdbc.password $MYSQL_PASSWORD
spark.sql.catalog.lab.jdbc.schema-version V1
spark.sql.catalog.lab.warehouse s3://warehouse/lab
spark.sql.catalog.lab.io-impl org.apache.iceberg.aws.s3.S3FileIO
spark.sql.catalog.lab.s3.endpoint http://minio:9000
spark.sql.catalog.lab.s3.path-style-access true
spark.sql.catalog.lab.client.region us-east-1
spark.sql.catalog.lab.s3.access-key-id labadmin
spark.sql.catalog.lab.s3.secret-access-key $MINIO_SECRET_KEY
spark.redaction.regex (?i)secret|password|token|access[.]?key
EOF
exec "$KYUUBI_HOME/bin/kyuubi" run
