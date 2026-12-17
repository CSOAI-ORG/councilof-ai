# Runs the repo's zero-dependency card verifier test suite (packages/gspc-card-verifier) on UBI 9 Node.
# Repo layout is mirrored so the suite's relative paths (../../public/...) resolve.
FROM registry.access.redhat.com/ubi9/nodejs-20:latest
COPY --chown=1001:0 .vendor/packages/gspc-card-verifier/ /opt/app-root/src/packages/gspc-card-verifier/
COPY --chown=1001:0 .vendor/public/ /opt/app-root/src/public/
WORKDIR /opt/app-root/src/packages/gspc-card-verifier
USER 1001
CMD ["npm", "test"]
