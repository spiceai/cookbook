#!/bin/bash
# throwaway CA and server certificate in $1; nothing is installed on the machine
mkdir -p "$1"; cd "$1"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=probe CA" -keyout ca.key -out ca.pem -addext basicConstraints=critical,CA:TRUE 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj "/CN=graph.microsoft.com" -keyout s.key -out s.csr 2>/dev/null
printf 'subjectAltName=DNS:graph.microsoft.com,DNS:login.microsoftonline.com,DNS:contoso.sharepoint.com\nextendedKeyUsage=serverAuth\nbasicConstraints=CA:FALSE\n' > ext
openssl x509 -req -in s.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 2 -extfile ext -out s.pem 2>/dev/null; cat ca.pem >> s.pem
