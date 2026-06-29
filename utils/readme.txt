README - Installing and Using s5cmd on the HPC
==============================================

1. Installation
---------------

Create a directory for user binaries:

    mkdir -p /lustre/utmp/pno/bin
    cd /lustre/utmp/pno/bin

Download the latest s5cmd release (adjust version if necessary):

    wget https://github.com/peak/s5cmd/releases/download/v2.3.0/s5cmd_2.3.0_Linux-64bit.tar.gz

or:

    curl -LO https://github.com/peak/s5cmd/releases/download/v2.3.0/s5cmd_2.3.0_Linux-64bit.tar.gz

Extract the archive:

    tar -xzf s5cmd_2.3.0_Linux-64bit.tar.gz
    chmod +x s5cmd

Test the installation:

    ./s5cmd version


2. Add s5cmd to the PATH
------------------------

Add the following line to ~/.bashrc:

    export PATH=/lustre/utmp/pno/bin:$PATH

Reload the shell:

    source ~/.bashrc

Check that s5cmd is available:

    which s5cmd
    s5cmd version


3. Configure S3 Credentials
---------------------------

s5cmd does NOT read ~/.s3cfg automatically.

Load the credentials from ~/.s3cfg:

    export AWS_ACCESS_KEY_ID=$(grep '^access_key' ~/.s3cfg | cut -d= -f2 | xargs)
    export AWS_SECRET_ACCESS_KEY=$(grep '^secret_key' ~/.s3cfg | cut -d= -f2 | xargs)

To avoid typing these commands every time, create a helper script:

    cat > ~/load_s3.sh <<EOF
    export AWS_ACCESS_KEY_ID=$(grep '^access_key' ~/.s3cfg | cut -d= -f2 | xargs)
    export AWS_SECRET_ACCESS_KEY=$(grep '^secret_key' ~/.s3cfg | cut -d= -f2 | xargs)
    EOF

Load the credentials:

    source ~/load_s3.sh


4. Test Access to the CloudFerro S3 Endpoint
--------------------------------------------

List available buckets:

    s5cmd \
      --endpoint-url https://s3.waw3-1.cloudferro.com \
      ls

List the contents of a bucket:

    s5cmd \
      --endpoint-url https://s3.waw3-1.cloudferro.com \
      ls s3://ibera-zarr-dev/


5. Typical Commands
-------------------

Upload a Zarr dataset:

    s5cmd \
      --endpoint-url https://s3.waw3-1.cloudferro.com \
      --numworkers 32 \
      sync \
      /path/to/my_dataset.zarr/ \
      s3://ibera-zarr-dev/work/my_dataset.zarr/

Copy recursively:

    s5cmd \
      --endpoint-url https://s3.waw3-1.cloudferro.com \
      cp --recursive \
      /path/to/my_dataset.zarr/ \
      s3://ibera-zarr-dev/work/my_dataset.zarr/

Check the size of a remote dataset:

    s5cmd \
      --endpoint-url https://s3.waw3-1.cloudferro.com \
      du s3://ibera-zarr-dev/work/my_dataset.zarr/

Delete a dataset:

    s5cmd \
      --endpoint-url https://s3.waw3-1.cloudferro.com \
      rm 's3://ibera-zarr-dev/work/my_dataset.zarr/*'


6. Notes
--------

- s5cmd is a standalone Go binary and does not depend on Python.
- It is significantly faster than s3cmd for Zarr datasets containing
  thousands or millions of small objects.
- The number of parallel transfers can be controlled with:

      --numworkers N

  Typical values are between 16 and 64 depending on the HPC system and
  network performance.
