from django.urls import path
from . import views

urlpatterns = [
    path('projects/', views.ProjectListView.as_view(), name='project_list'),
    path('projects/new/', views.ProjectCreateView.as_view(), name='project_create'),
    path('projects/<int:pk>/', views.ProjectDetailView.as_view(), name='project_detail'),
    path('projects/<int:project_id>/sections/add/', views.add_section, name='add_section'),
    path('sections/<int:section_id>/edit/', views.edit_section, name='edit_section'),
    path('sections/<int:section_id>/subsplits/add/', views.add_subsplit, name='add_subsplit'),
    path('subsplits/<int:subsplit_id>/edit/', views.edit_subsplit, name='edit_subsplit'),
    path('subsplits/<int:subsplit_id>/blocks/add/', views.add_billing_block, name='add_billing_block'),
    path('blocks/<int:block_id>/edit/', views.edit_billing_block, name='edit_billing_block'),
    path('blocks/<int:block_id>/rows/add/', views.add_billing_row, name='add_billing_row'),
    path('rows/<int:row_id>/edit/', views.edit_billing_row, name='edit_billing_row'),
    path('rows/<int:row_id>/delete/', views.delete_billing_row, name='delete_billing_row'),
]
