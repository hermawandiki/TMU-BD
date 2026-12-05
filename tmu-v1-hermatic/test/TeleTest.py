#!/usr/bin/env python3
import requests
from requests.models import StreamConsumedError
from requests.exceptions import Timeout

teleURL = 'http://192.168.137.87:1444/api/transformer/sendNotificationToTelegramGroup'
data1 = {'message':'test'}

r = requests.post(teleURL, data = data1, timeout = 5, verify = False)