from django.core.management.base import BaseCommand

from knowledge_base.rag import build_index


class Command(BaseCommand):
    help = "Rebuild the ChromaDB index from knowledge_base/documents."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"Indexed {build_index()} chunks."))
