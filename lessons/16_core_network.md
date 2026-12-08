# Lesson 16 - The 5G core network

**Level:** intermediate | **Run:** `python examples/16_core_network.py` | **Code:** `fiveg/corenet.py`

**In one sentence:** behind the base stations sits the **core network**, a set of
computer programs that check who you are, set up your data connection, and route
your data to the internet.

## The radio is only half the story

Everything up to now happened between your phone and the base station (the
**radio access network**). But the base station does not know your phone number,
your price plan, or where the internet is. That is the job of the **core**.

In 5G the core is not one big box. It is a group of separate programs called
**network functions**, each with one job:

| function | full name | its job, in plain words |
|----------|-----------|-------------------------|
| **AMF** | Access and Mobility Management | "the front desk": who is registered and where they are |
| **AUSF** | Authentication Server | checks that your SIM card is genuine |
| **UDM** | Unified Data Management | the database with your subscription and SIM keys |
| **SMF** | Session Management | sets up your data connection and picks a UPF |
| **PCF** | Policy Control | the rules: which quality of service you get |
| **UPF** | User Plane Function | the router your actual data flows through |

## Two kinds of traffic

* **Control plane (signalling):** messages *about* the connection, such as "here
  is my ID" or "set up a session". They go phone → base station → AMF → other
  functions.
* **User plane (data):** your actual video, web pages and messages. They go
  phone → base station → **UPF** → internet, and never touch the AMF.

Keeping them apart means the data path can be short and fast, while the
signalling can run in a central data centre.

## Step 1: registration ("let me in")

When you switch your phone on (after initial access, Lesson 11), it
**registers**. In 16 messages:

1. The phone asks to register. The AMF gets the request.
2. The AMF asks the AUSF to check the phone. The AUSF gets the keys from the UDM.
3. The phone receives a **challenge** (a puzzle only the real SIM can solve) and
   answers it.
4. The AUSF checks the answer. Only then does the AMF fetch your subscription and
   reply **"registration accept"**.

With the core 300 km away this takes about **26 ms** in this model.

## Step 2: a data session ("connect me to the internet")

Registered is not the same as online. The phone also asks for a **PDU session**
(PDU = protocol data unit, simply "packets"). The SMF asks the PCF for the rules,
chooses a UPF, sets up the path, and the phone gets an **IP address**. That takes
10 messages (about **15 ms**).

After that, waking up from sleep only needs a short **service request** (8
messages, about 13 ms) because the session already exists.

## Quality of service: different flows, different promises

Not all traffic is equal. Each flow gets a **5QI** (5G QoS Identifier) with a
promised delay and error rate:

| 5QI | type | delay budget | example |
|-----|------|--------------|---------|
| 1 | guaranteed bit rate | 100 ms | voice call |
| 3 | guaranteed bit rate | 50 ms | online gaming |
| 82 | delay critical | 10 ms | factory automation |
| 85 | delay critical | 5 ms | power-grid control |
| 9 | best effort | 300 ms | web, video streaming |

The base station's scheduler (Lesson 12) and the slices (Lesson 17) use these
numbers to decide who goes first.

## Edge computing: move the UPF closer

Light in optical fibre covers about **200 km per millisecond**. If the UPF and the
server are far away, every round trip pays for the distance twice:

| UPF and server | distance | ping time |
|----------------|----------|-----------|
| at the edge, next to the base station | 5 km | 4.5 ms |
| regional data centre | 100 km | 5.4 ms |
| national data centre | 600 km | 10.4 ms |
| another country | 1500 km | 19.4 ms |

Moving the UPF from 600 km away to the edge saves **6 ms** on every round trip.
That is why low-latency services (Lesson 18) need **edge computing**: a UPF and a
server right next to the base stations.

## Simplifications

The message lists are shortened versions of 3GPP TS 23.502. All core functions sit
in one place, every hop inside the core takes 1 ms, and queueing is ignored.

## Exercises

1. In the animation, run "Registration" with the core 50 km and then 1000 km away.
   Which messages slow down?
2. Switch the data path to the edge. How much faster is the ping?
3. Why can the AMF stay far away while the UPF should be close?
