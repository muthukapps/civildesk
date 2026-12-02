from django.urls import path
from . import views

urlpatterns = [
    path('projects/', views.ProjectListView.as_view(), name='project_list'),
    path('projects/new/', views.ProjectCreateView.as_view(), name='project_create'),
    path('projects/<int:pk>/', views.ProjectDetailView.as_view(), name='project_detail'),
    path('phases/<int:phase_id>/edit/', views.edit_phase, name='edit_phase'),
    path('phases/<int:phase_id>/sections/add/', views.add_section, name='add_section'),
    path('sections/<int:section_id>/edit/', views.edit_section, name='edit_section'),
    path('sections/<int:section_id>/subsplits/add/', views.add_subsplit, name='add_subsplit'),
    path('subsplits/<int:subsplit_id>/edit/', views.edit_subsplit, name='edit_subsplit'),
    path('subsplits/<int:subsplit_id>/delete/', views.delete_subsplit, name='delete_subsplit'),
    path('subsplits/<int:subsplit_id>/blocks/add/', views.add_billing_block, name='add_billing_block'),
    path('blocks/<int:block_id>/edit/', views.edit_billing_block, name='edit_billing_block'),
    path('blocks/<int:block_id>/columns/add/', views.add_block_column, name='add_block_column'),
    path('blocks/<int:block_id>/columns/remove/', views.remove_block_column, name='remove_block_column'),
    path('blocks/<int:block_id>/rows/add/', views.add_billing_row, name='add_billing_row'),
    path('rows/<int:row_id>/edit/', views.edit_billing_row, name='edit_billing_row'),
    path('rows/<int:row_id>/delete/', views.delete_billing_row, name='delete_billing_row'),
    path('projects/<int:pk>/documents/', views.ProjectDocumentsView.as_view(), name='project_documents'),
    path('projects/<int:pk>/activity/', views.ProjectActivityView.as_view(), name='project_activity'),
    path('projects/<int:project_id>/export/excel/', views.export_project_excel, name='export_project_excel'),
    path('sections/<int:section_id>/export/excel/', views.export_section_excel, name='export_section_excel'),
    path('projects/<int:project_id>/documents/add/', views.upload_project_document, name='upload_project_document'),
    path('sections/<int:section_id>/documents/add/', views.upload_document, name='upload_document'),
    path('documents/<int:doc_id>/delete/', views.delete_document, name='delete_document'),
]
