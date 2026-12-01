FROM apache/kyuubi:1.12.0@sha256:dc5fa35defda018887ae6867e573fe62a502b96fe0b960d5176f5b88c651d823 AS gateway
FROM apache/spark:4.0.1-python3@sha256:acfe7e06e95dd13aa32ee03c464766900d52fba15f58e421f8e1213ec041bb94
USER root
COPY --from=gateway --chown=185:0 /opt/kyuubi /opt/kyuubi
COPY kyuubi-start.sh /usr/local/bin/lql-kyuubi
RUN mkdir -p /opt/kyuubi/conf && chown -R 185:0 /opt/kyuubi
USER 185
ENV KYUUBI_HOME=/opt/kyuubi SPARK_HOME=/opt/spark KYUUBI_CONF_DIR=/opt/kyuubi/conf
WORKDIR /opt/kyuubi
ENTRYPOINT ["bash","/usr/local/bin/lql-kyuubi"]
