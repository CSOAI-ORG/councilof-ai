# One UBI 9 Python image for engine, signer, verifier/receiver, scoreboard and watcher.
# Reuses repo code verbatim (staged into .vendor/ by up.sh from the same git commit).
FROM registry.access.redhat.com/ubi9/python-311:latest
RUN pip install --no-cache-dir "cryptography>=42,<47"
COPY .vendor/spaces/gspc-auto-measure/ /opt/lab/gspc-auto-measure/
COPY .vendor/harness/gspc-top100/verify_card.py /opt/lab/verify/verify_card.py
COPY .vendor/scripts/adapters/staged_leaves.py /opt/lab/vendor/adapters/staged_leaves.py
COPY .vendor/SOURCE_REVISION /opt/lab/SOURCE_REVISION
COPY services/ /opt/lab/services/
ENV PYTHONUNBUFFERED=1 LAB_DATA=/data
USER 1001
WORKDIR /opt/lab/services
