# Piped backend built from piped.jar (made on the laptop by backend/build.sh).
# Same runtime as the official 1337kavin/piped image (its Dockerfile's last stage).
FROM eclipse-temurin:21-jre

RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app/

COPY hotspot-entrypoint.sh docker-healthcheck.sh /
RUN chmod +x /hotspot-entrypoint.sh /docker-healthcheck.sh

COPY piped.jar /app/piped.jar
COPY VERSION .

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 CMD /docker-healthcheck.sh
ENTRYPOINT ["/hotspot-entrypoint.sh"]
