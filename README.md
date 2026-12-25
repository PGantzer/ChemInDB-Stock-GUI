# ChemInDB-Stock-GUI
ChemInDB-Stock-GUI is a web interface for [ChemInDB-Stock](https://github.com/PGantzer/ChemInDB-Stock),
the chemical stock management extension of the [ChemInDB](https://github.com/PGantzer/ChemInDB) database.

It allows to search chemicals, to follow the ones in use, and to update the stock from a file.
Search is possible by structure (drawn with [Ketcher](https://github.com/epam/ketcher)), name, CAS number and barcode.

## Available pages
| Page                                    | Access         | Content                                                                       |
|-----------------------------------------|----------------|-------------------------------------------------------------------------------|
| Graphical search                        | everyone       | similarity, substructure and exact search of a drawn structure                |
| Text search                             | everyone       | search by chemical name, CAS number or barcode                                |
| In use                                  | everyone       | the chemicals currently used                                                  |
| Container page                          | everyone       | details and history of a container; use, free or empty it with a user barcode |
| Update                                  | administrators | update of the stock from a file                                               |
| Users, Barcode to CAS, CAS to SMILES    | administrators | users; CAS numbers of some barcodes; SMILES of CAS numbers unknown to PubChem |

## Easy installation
This setup is intended for easy and fast installation, using Docker to manage a contained local build without changing
the computer installation.

### Requirements
- git, to copy the GitHub repository of ChemInDB-Stock-GUI.
- Docker with Docker Compose and Internet access

### Step by step
#### Copy the code to your computer
```bash
git clone https://github.com/PGantzer/ChemInDB-Stock-GUI.git
cd ChemInDB-Stock-GUI
```
#### Settings file
Please copy the [example.env](./example.env) file to the ChemInDB-Stock-GUI folder and rename it to .env (no filename before the dot):
`cp example.env .env`.<br />
Modify its content to fit your installation: it contains the database settings of ChemInDB (`DB_*`) and the
settings of the GUI (`GUI_*`).

| Setting           | Default                             | Content                                                                        |
|-------------------|-------------------------------------|--------------------------------------------------------------------------------|
| `DB_PASSWORD`     | `none (required)`                   | Password of the database **to change to a complicated value**                  |
| `GUI_TITLE`       | `Chemicals Storage`                 | title of the pages                                                             |
| `GUI_HOST`        | `127.0.0.1`                         | address of this computer where the GUI is reachable                            |
| `GUI_PORT`        | `8000`                              | port of this computer where the GUI is reachable                               |
| `GUI_TIMEZONE`    | time zone of the computer           | IANA name of the lab's time zone (e.g. `Asia/Tokyo`), for dates                |
| `GUI_FILE_FORMAT` | `wui.file_formats.simple:SimpleCSV` | format of the stock files, as `module:Class` (see [Stock files](#stock-files)) |

_Choose `GUI_TIMEZONE` before the first stock update:_ the entry dates of the files are read in this time zone,
so changing it later changes the stored dates at the next update. <br />
**Also, `DB_PASSWORD` setting should not be forgotten.**

#### Installation
Inside the ChemInDB-Stock-GUI folder, where your new .env file sits, run the following command:
```bash
docker compose up --build -d 
```
The GUI is then reachable at `http://GUI_HOST:GUI_PORT` with the values of the .env file,
e.g. http://127.0.0.1:8000 with the example settings.<br />
To give access to other computers, see the Production note in Start the GUI.

#### First user
Finally, create the first administrator in order to be able to update the database, create users, and more, through the GUI.
The administration pages ask indeed for the barcode of an administrator, which therefore works as a password.<br /> 
Create the first administrator with:
```bash
docker compose run --rm gui python scripts/create_admin.py
```
Any user can use, free and empty containers with their barcode; only administrators can change an empty
(Unavailable) container, and update the stock.<br/>
The other users, administrators or not, are then created on the Users page.

#### Upgrades
If a new version of ChemInDB-Stock-GUI or of one of the libraries is available,
you can upgrade the GUI following this code within the GUI folder:
```bash
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backup_$(date +%F).sql #database backup
git pull
docker compose up -d --build
```


## Advanced installation
This setup is intended for customizable installations.<br />
Installation is composed of two parts: installation of the application and installation of the database.

ChemInDB-Stock-GUI is an application that might need adaptations to each lab's needs (for instance, the format of the
stock files), and is therefore not installable using PyPI: it is installed by cloning the repository,
with [Poetry](https://python-poetry.org) as package manager.

### Requirements
- Python 3.11 to 3.14.
- [Poetry](https://python-poetry.org/docs/) 2.
- git, to copy the GitHub repository of ChemInDB-Stock-GUI.
- PostgreSQL 13 or later with the `intarray` extension (or its docker image)
- Internet access to download the required libraries at installation, and to ask
[PubChem](https://pubchem.ncbi.nlm.nih.gov) for the structures of new CAS numbers during stock updates.

### Application installation
Clone the repository, then install the dependencies and the front-end libraries from its folder:
```bash
git clone https://github.com/PGantzer/ChemInDB-Stock-GUI.git
cd ChemInDB-Stock-GUI
poetry install
poetry run python scripts/fetch_staticfiles.py
```
Poetry creates a virtual environment by itself with the dependencies, including ChemInDB and ChemInDB-Stock.
Commands are run within it with `poetry run`, for instance `poetry run python` for a python shell.

The front-end libraries are downloaded into `wui/static/vendor` and `wui/static/standalone` (Ketcher),
in the versions given in [scripts/fetch_staticfiles.py](./scripts/fetch_staticfiles.py).

### Database setting
A PostgreSQL database is storing ChemInDB and ChemInDB-Stock information.
It needs to be set up at installation and migrated when the code is updated.

#### Settings
First, please copy the [example.env](./example.env) file to the ChemInDB-Stock-GUI folder
and rename it to .env (no filename before the dot).
Modify its content to fit your installation: it contains the database settings of ChemInDB (`DB_*`) and the
settings of the GUI (`GUI_*`).
Environment variables with the same names take precedence over the .env file.

| Setting                   | Default                             | Content                                                                         |
|---------------------------|-------------------------------------|---------------------------------------------------------------------------------|
| `GUI_TITLE`               | `Chemicals Storage`                 | title of the pages                                                              |
| `GUI_HOST`                | `127.0.0.1`                         | address the GUI listens on                                                      |
| `GUI_PORT`                | `8000`                              | port the GUI listens on                                                         |
| `GUI_TIMEZONE`            | time zone of the computer           | IANA name of the lab's time zone (e.g. `Asia/Tokyo`), for dates                 |
| `GUI_DEBUG`               | `False`                             | `True` reloads the code on changes and shows the API docs at `/docs`            |
| `GUI_FORWARDED_ALLOW_IPS` | `127.0.0.1`                         | address of the reverse proxy, trusted for the address of the clients            |
| `GUI_FILE_FORMAT`         | `wui.file_formats.simple:SimpleCSV` | format of the stock files, as `module:Class` (see [Stock files](#stock-files))  |

_Choose `GUI_TIMEZONE` before the first stock update:_ the entry dates of the files are read in this time zone,
so changing it later changes the stored dates at the next update.

#### Install the database
Please follow the [Install the database](https://github.com/PGantzer/ChemInDB#install-the-database)
section of ChemInDB, using the docker-compose.yaml file it provides and the .env file above.

#### Database initialization
From the ChemInDB-Stock-GUI folder, the following command creates the tables of ChemInDB and ChemInDB-Stock.
Please run it again after each update of the code (see [Updating](#updating)).
```bash
poetry run chemindb-stock-alembic upgrade heads
```
ChemInDB-Stock manages the migrations of ChemInDB and its own together:
see [ChemInDB-Stock](https://github.com/PGantzer/ChemInDB-Stock) for more details.

#### First user
The administration pages ask for the barcode of an administrator, which therefore works as a password.<br />
The first administrator is created from python, using either a dedicated script, or command-line code.

- Using the dedicated script, from the ChemInDB-Stock-GUI folder
  ```bash
  poetry run python scripts/create_admin.py 
  ```

- Using command line (`poetry run python`, from the ChemInDB-Stock-GUI folder):
  ```python
  from sqlalchemy.orm import Session
  from chemindb_stock import User, make_engine
  
  with Session(make_engine()) as session:   # connects to the database with the settings of the .env file
      # change the name and the barcode below
      session.add(User(name='Administrator', barcode='administrator_barcode', type='admin'))
      session.commit()
  ```
The other users, administrators or not, can be created later on the [Users page](#administration-pages).
Any user can use, free and empty containers with their barcode; only administrators can change an empty
(Unavailable) container, and update the stock.

#### Start the GUI
From the ChemInDB-Stock-GUI folder:
```bash
poetry run python -m wui
```
The GUI is then reachable at `http://GUI_HOST:GUI_PORT` with the values of the .env file,
e.g. http://127.0.0.1:8000 with the example settings.

- _Development._ With `GUI_DEBUG="True"`, the GUI restarts when the code is modified, and the API documentation is
  available at `/docs`. Do not use it for an installation used in the lab.
- _Production._ Keep `GUI_DEBUG="False"` and `GUI_HOST="127.0.0.1"`, and give access to other computers through
  a reverse proxy, such as [nginx](https://nginx.org), which also handles the HTTPS certificates.
  Its upload size limit (`client_max_body_size` for nginx) must accept the stock files.
  Please take the appropriate security measures like for any website.

#### Updating
To keep your installation up to date, please stop the GUI, run the following commands from the
ChemInDB-Stock-GUI folder, and restart the GUI:
```bash
git pull                                            # gets the latest code
poetry install                                      # installs the dependencies of the latest code
poetry run python scripts/fetch_staticfiles.py      # front-end libraries, if their versions changed
poetry run chemindb-stock-alembic upgrade heads     # database migrations, if required
```

## Stock update and stock files
The Update page reads a file listing all the containers of the stock. By default, it is a CSV file:
- UTF-8, comma-separated, one container per line;
- first line: the column names `barcode`, `chemical_name`, `maker`, `CAS`, `quantity`, `quantity_unit`,
  `storage_place`, `storage_place_precise`, `entry_date`; other columns are ignored;
- dates as YYYY-MM-DD.

New barcodes are added, known ones are updated, and the containers that are no longer in the file
are set to Unavailable. The structure of a container comes from its CAS number: from the CAS to SMILES page,
else from PubChem. When a file has no CAS number for a container, or a wrong one, the Barcode to CAS page sets it.

Another file format can be used by writing a subclass of `FileFormat`
([wui/file_formats](./wui/file_formats/__init__.py)) in any importable module, and naming it
in `GUI_FILE_FORMAT`.

## Administration pages
Unlike the other pages, the Users, Barcode to CAS and CAS to SMILES pages are not linked in the navigation bar:
please open them with the following links, relative to the address of the GUI (e.g. http://127.0.0.1:8000/users).
Each page first asks for the barcode of an administrator, then shows its list and a form to add new entries.

| Page           | Relative URL | Content                                                                         |
|----------------|--------------|---------------------------------------------------------------------------------|
| Users          | /users       | List current users and add new ones (administrators or not)                     |
| Barcode to CAS | /barcode2cas | List current barcodes for which a CAS is manually assigned and add new ones     |
| CAS to SMILES  | /cas2smiles  | List current CAS numbers having a SMILES in the database and add new ones       |


[//]: # (## Reference)

[//]: # (Please cite [] when using this software.)