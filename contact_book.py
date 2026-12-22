import json
import os
import re
import tempfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONTACTS_FILE = os.path.join(BASE_DIR, "contacts.json")


def _backup_corrupt_file(path):
    """Move unreadable contact data aside so recovery never overwrites it."""
    backup_path = f"{path}.corrupt"
    suffix = 1
    while os.path.exists(backup_path):
        backup_path = f"{path}.corrupt.{suffix}"
        suffix += 1
    os.replace(path, backup_path)
    print(f"Warning: invalid contact data was preserved at {backup_path}")


class Contact:
    def __init__(self, name, phone, email):
        self.name = name.strip()
        self.phone = phone.strip()
        self.email = email.strip()
        if not self.is_valid_name(self.name):
            raise ValueError("Invalid name: Name cannot be empty and must only contain letters and spaces.")
        if not self.is_valid_phone(self.phone):
            raise ValueError("Invalid phone number: Phone number must contain at least 10 digits.")
        if not self.is_valid_email(self.email):
            raise ValueError("Invalid email address format.")

    @staticmethod
    def is_valid_name(name):
        return bool(name) and all(char.isalpha() or char.isspace() for char in name)

    @staticmethod
    def is_valid_phone(phone):
        digits = "".join(char for char in phone if char.isdigit())
        return len(digits) >= 10

    @staticmethod
    def is_valid_email(email):
        return re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", email) is not None

    def to_dict(self):
        return {"name": self.name, "phone": self.phone, "email": self.email}


class ContactBook:
    def __init__(self, contacts_file=CONTACTS_FILE):
        self.contacts_file = contacts_file
        self.contacts = self.load_contacts()

    def reload(self):
        """Re-read the shared file so changes made through the web UI are kept."""
        self.contacts = self.load_contacts()

    def load_contacts(self):
        if not os.path.exists(self.contacts_file):
            return []
        try:
            with open(self.contacts_file, "r", encoding="utf-8") as file:
                data = json.load(file)
        except (json.JSONDecodeError, UnicodeDecodeError):
            _backup_corrupt_file(self.contacts_file)
            return []
        if isinstance(data, dict) and isinstance(data.get("contacts"), list):
            data = data["contacts"]
        valid = isinstance(data, list) and all(
            isinstance(contact, dict)
            and all(isinstance(contact.get(key), str) for key in ("name", "phone", "email"))
            for contact in data
        )
        if not valid:
            _backup_corrupt_file(self.contacts_file)
            return []
        return data

    def save_contacts(self):
        temp_path = None
        try:
            directory = os.path.dirname(os.path.abspath(self.contacts_file))
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=directory,
                prefix=f".{os.path.basename(self.contacts_file)}.", suffix=".tmp",
                delete=False,
            ) as file:
                temp_path = file.name
                json.dump(self.contacts, file, indent=4, ensure_ascii=False)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp_path, self.contacts_file)
            return True
        except (OSError, TypeError, ValueError) as error:
            print(f"Error saving contacts: {error}")
            if temp_path and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            return False

    def add_contact(self, name, phone, email):
        try:
            new_contact = Contact(name, phone, email).to_dict()
        except ValueError as error:
            print(f"Error adding contact: {error}")
            return False
        self.reload()
        if any(contact["name"].lower() == new_contact["name"].lower() for contact in self.contacts):
            print("Error: A contact with that name already exists.")
            return False
        self.contacts.append(new_contact)
        if not self.save_contacts():
            self.contacts.pop()
            return False
        print(f"Contact '{name}' added successfully!")
        return True

    def display_contacts(self):
        self.reload()
        if not self.contacts:
            print("\nNo contacts found.")
            return
        sorted_contacts = sorted(self.contacts, key=lambda contact: contact["name"].lower())
        print("\n" + "-" * 80)
        print(f"{'Name':<25} | {'Phone':<15} | {'Email':<20}")
        print("-" * 80)
        for contact in sorted_contacts:
            print(f"{contact['name']:<25} | {contact['phone']:<15} | {contact['email']:<20}")
        print("=" * 80)
        print(f"Total: {len(self.contacts)} contacts")

    def search_contact(self, query):
        self.reload()
        query_lower = query.lower()
        results = [
            contact for contact in self.contacts
            if query_lower in contact["name"].lower()
            or query_lower in contact["phone"].lower()
            or query_lower in contact["email"].lower()
        ]
        if not results:
            print(f"\nNo contacts found with name containing '{query}'.")
            return []
        print(f"\nFound {len(results)} results")
        print("-" * 80)
        print(f"{'Name':<25} | {'Phone':<15} | {'Email':<20}")
        print("-" * 80)
        for contact in results:
            print(f"{contact['name']:<25} | {contact['phone']:<15} | {contact['email']:<20}")
        print("-" * 80)
        return results

    def update_contact(self, name):
        self.reload()
        contact = next((item for item in self.contacts if item["name"].lower() == name.lower()), None)
        if not contact:
            print(f"Error: Contact '{name}' not found.")
            return False
        print(f"Name: {contact['name']}")
        print(f"Phone: {contact['phone']}")
        print(f"Email: {contact['email']}")
        print("\nLeave a field empty to keep the current value.")
        new_name = input(f"New name [{contact['name']}]: ").strip() or contact["name"]
        new_phone = input(f"New phone [{contact['phone']}]: ").strip() or contact["phone"]
        new_email = input(f"New email [{contact['email']}]: ").strip() or contact["email"]
        try:
            Contact(new_name, new_phone, new_email)
        except ValueError as error:
            print(f"Error updating contact: {error}")
            return False
        # The file may have changed while the user was typing; re-read it and
        # apply the edit to the current version of the contact.
        self.reload()
        contact = next((item for item in self.contacts if item["name"].lower() == name.lower()), None)
        if not contact:
            print(f"Error: Contact '{name}' no longer exists.")
            return False
        if new_name.lower() != contact["name"].lower() and any(
            item["name"].lower() == new_name.lower() for item in self.contacts
        ):
            print("Error: Another contact with that name already exists.")
            return False
        original = contact.copy()
        contact.update({"name": new_name, "phone": new_phone, "email": new_email})
        if not self.save_contacts():
            contact.update(original)
            return False
        print(f"Contact '{name}' updated successfully!")
        return True

    def delete_contact(self, name):
        self.reload()
        index = next(
            (index for index, contact in enumerate(self.contacts)
             if contact["name"].lower() == name.lower()),
            None,
        )
        if index is None:
            print(f"Error: Contact '{name}' not found.")
            return False
        confirm = input(f"Are you sure you want to delete '{name}'? (yes/no): ").strip().lower()
        if confirm != "yes":
            print("Deletion cancelled.")
            return False
        self.reload()
        index = next(
            (index for index, contact in enumerate(self.contacts)
             if contact["name"].lower() == name.lower()),
            None,
        )
        if index is None:
            print(f"Error: Contact '{name}' no longer exists.")
            return False
        deleted = self.contacts.pop(index)
        if not self.save_contacts():
            self.contacts.insert(index, deleted)
            return False
        print(f"Contact '{name}' deleted successfully!")
        return True

    def menu(self):
        print("\n" + "=" * 80)
        print("Contact Book - Terminal CLI")
        print("=" * 80)
        print("1. View All Contacts")
        print("2. Add Contact")
        print("3. Search Contact by Name")
        print("4. Edit Contact")
        print("5. Delete Contact")
        print("0. Save and Exit")
        return input("\nSelect an option: ").strip()

    def run(self):
        while True:
            choice = self.menu()
            if choice == "1":
                self.display_contacts()
            elif choice == "2":
                print("\nAdd New Contact")
                self.add_contact(input("Name: ").strip(), input("Phone: ").strip(), input("Email: ").strip())
            elif choice == "3":
                self.search_contact(input("\nSearch for: ").strip())
            elif choice == "4":
                self.update_contact(input("\nEnter name of contact to update: ").strip())
            elif choice == "5":
                self.delete_contact(input("\nEnter name of contact to delete: ").strip())
            elif choice == "0":
                # Every add/edit/delete is written to disk immediately, so exiting
                # does not rewrite the file (that could overwrite web UI changes).
                print("\nAll changes are saved. Goodbye!")
                break
            else:
                print("Invalid choice. Please enter a number between 0 and 5.")


if __name__ == "__main__":
    try:
        ContactBook().run()
    except OSError as error:
        print(f"Unable to load contacts: {error}")
