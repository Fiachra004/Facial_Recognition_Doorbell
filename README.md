# Group 6 Knock Doorbell

### Run (windows/raspberry pi)
##### Prerequisites
Ensure npm is installed. May require downloading and installing node.js.
Create a virtual environment inside root folder.
```
python -m venv venv
```
##### Build frontend
Inside the project root:
```
cd frontend
npm install .
npm run build
```
##### Setup python packages
Enter virtual environment. Replace XXX with 310 for python 3.10 etc. to 3.12 or use `_pi` for raspberry pi. Inside the project root:
```
pip install -r requirementsXXX.txt
```
to install required packages. Then
```
cd backend
python wsgi.py
```
to run.


### Backend structure
*certificates/* - Contains files required for ssl which forces https for the browsers.

*services/* - Contains code for our main features.

*templates/* - Contains the html pages for basic website, will be replaced by the frontend.

*database.py* - Contains the representation of user details in the database as well as ensuring admin login details exist.

*logger.py* - Contains a simple logger for the app, uses static methods.

*shared.py* - Flask and our services run on different threads, this is required to ensure data is correct, etc.

*views.py* - Contains main page and required apis.

*wsgi.py* - Entry point of the backend


### Arduino Libraries

- https://github.com/Seeed-Studio/Seeed_Arduino_UltrasonicRanger/

*Also included in the arduino folder.*
