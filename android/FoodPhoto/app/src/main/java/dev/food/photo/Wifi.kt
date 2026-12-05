package dev.food.photo

import java.net.URL
import java.security.KeyStore
import java.security.cert.CertificateFactory
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.TrustManagerFactory

private const val certificate = """-----BEGIN CERTIFICATE-----
MIIDHjCCAgagAwIBAgIJAJZL5nMoXNJ7MA0GCSqGSIb3DQEBCwUAMB0xGzAZBgNV
BAMMEkZvb2RQaG90byBMb2NhbCBDQTAeFw0yNjEyMDUxMDUyNDFaFw0zMTExMDkx
MDUyNDFaMB0xGzAZBgNVBAMMEkZvb2RQaG90byBMb2NhbCBDQTCCASIwDQYJKoZI
hvcNAQEBBQADggEPADCCAQoCggEBANeR+O4qprdnTWKmciflDGHCjlJVKcSruMsC
Wf5c4clkkTPdCy+0A01GnjBo+fCLF10N3XsQhg34uiaaF2dyyQoeA06wu/N8TY2N
VWLqFLgfmrYllUSCGyjq0T2aYUXo8Sfm98t8aJe0o2+3xMIegbs/CtpCJ/LST0/A
eF1JX4WgxuFhVD7gmhAEGqgpfZNGBU+kusw0+Okx++XbZvt7izqAUhINezGImF8G
Z/5hLOnr3Xu85ba39SfTzKZHmeWeThUoD5zfe34189bTGUQl9U8I7OkejJxHUQTR
ko79wnvR2dMTDP1+DG26B+2VACruFgsA6Mcswqjy9Ny1CaNl6qkCAwEAAaNhMF8w
JwYDVR0RBCAwHocEwKgfeYIWTWFjQm9vay1Qcm8tS0FXQS5sb2NhbDAPBgNVHRMB
Af8EBTADAQH/MA4GA1UdDwEB/wQEAwICpDATBgNVHSUEDDAKBggrBgEFBQcDATAN
BgkqhkiG9w0BAQsFAAOCAQEAsQ91Y4MKbnUMQruP9/rgEn+T16obGwkXZBAgz3Fw
E7mgrU1/LkBve+P1lWiWVaLkkCJeD6KPTtRIra5bgZtFkdsqPZM1DlnGI5YnCCAR
RiuiZ4avmAlnW3ObZi8zavpkUv6d/SJRlkLknm+n31DCL044kodOlICxXDnIr1Bv
WC49Ehv2k5jyhckPctK18PsRYGqEfKZMNmfe09rIvZBST4BsoBSXnaUIA4U4gDPn
YHqU/mwyljMnN3Q1OxvsQm4JkBtmaRy0k/cnluBlKoIchR/H96UF34GgZZnpPZWA
JvGmccuCH6z0IYpVbJ6X+vCYIVIBrKzjYNiJOJaEQw9UQA==
-----END CERTIFICATE-----
"""

private val wifiFactory by lazy {
    val cert = CertificateFactory.getInstance("X.509")
        .generateCertificate(certificate.byteInputStream())
    val store = KeyStore.getInstance(KeyStore.getDefaultType())
    store.load(null, null)
    store.setCertificateEntry("foodphoto", cert)
    val trust = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm())
    trust.init(store)
    SSLContext.getInstance("TLS").apply {
        init(null, trust.trustManagers, null)
    }.socketFactory
}

fun wifiConnection(path: String): HttpsURLConnection {
    val connection = URL("https://192.168.31.121:8788/$path").openConnection() as HttpsURLConnection
    connection.sslSocketFactory = wifiFactory
    connection.instanceFollowRedirects = false
    return connection
}
