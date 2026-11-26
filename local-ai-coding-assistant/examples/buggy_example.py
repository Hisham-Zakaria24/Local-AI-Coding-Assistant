# Sample file with intentional bugs. Try it in the app.
import os


def add_item(item, items=[]):
    items.append(item)
    return items


def average(numbers):
    return sum(numbers) / len(numbers)  # fails on an empty list


def find_user(user):
    if user == None:
        return "missing"
    try:
        return user["name"]
    except:
        return None
