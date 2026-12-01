FROM golang:1.24.7-alpine3.22@sha256:fc2cff6625f3c1c92e6c85938ac5bd09034ad0d4bc2dfb08278020b68540dbb5 AS builder
WORKDIR /src
ADD https://codeload.github.com/minio/minio/tar.gz/refs/tags/RELEASE.2025-09-07T16-13-09Z /tmp/minio.tgz
RUN echo 'c9598dcce3440977e79f787f2ba0e7e4d92c8d556bd51e7cef3785bafd6635f3  /tmp/minio.tgz' | sha256sum -c - && tar xzf /tmp/minio.tgz --strip-components=1
RUN CGO_ENABLED=0 go build -p 2 -trimpath -o /out/minio .
FROM alpine:3.22.2@sha256:4b7ce07002c69e8f3d704a9c5d6fd3053be500b7f1c69fc0d80990c2ad8dd412
RUN addgroup -g 10001 lab && adduser -D -u 10001 -G lab lab && mkdir /data && chown lab:lab /data
COPY --from=builder /out/minio /usr/local/bin/minio
USER lab
ENTRYPOINT ["minio"]
