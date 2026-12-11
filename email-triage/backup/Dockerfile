#Ryan McCone - 40403535
FROM postgres:16-alpine

RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app
COPY backup.sh /usr/local/bin/backup.sh
RUN chmod +x /usr/local/bin/backup.sh

USER app
CMD ["/usr/local/bin/backup.sh"]
